"""Coordinate Heat/Cool writes for explicitly associated native zones."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass

from homeassistant.exceptions import HomeAssistantError

from .api import Zone
from .equipment_model import build_equipment_models, get_equipment_parent_id

_SHARED_MODES = frozenset({"heat", "cool"})


def supported_zone_modes(zone: Zone) -> set[str]:
    """Return explicitly advertised modes."""
    return {mode.strip().lower() for mode in (zone.supported_modes or "").split(",")}


@dataclass
class PendingMode:
    """Track dispatched writes until a later coordinator snapshot observes them."""

    snapshot: list
    targets: set[str]
    mode: str
    uncertain: bool = False


class EquipmentModeCoordinator:
    """Serialize native thermostat mode commands independently per equipment."""

    def __init__(self, coordinator, definitions) -> None:
        self._coordinator = coordinator
        self._definitions = [
            group for group in definitions
            if isinstance(group, dict)
            and group.get("equipment_type", "geothermal_hvac") in ("geothermal_hvac", "hvac")
        ]
        self._locks: dict[str, asyncio.Lock] = {}
        self._pending: dict[str, PendingMode] = {}

    async def async_set_mode(self, device_id: str, zone_id: int, mode: str) -> bool:
        """Dispatch a grouped command or leave standalone behavior to the caller."""
        equipment_id = get_equipment_parent_id(device_id, self._definitions)
        if equipment_id is None:
            if any(
                isinstance(group, dict) and device_id in group.get("device_ids", ())
                for group in self._definitions
            ):
                raise HomeAssistantError("Equipment membership is ambiguous")
            return False

        async with self._locks.setdefault(equipment_id, asyncio.Lock()):
            await self._async_apply(equipment_id, f"{device_id}:{zone_id}", mode)
        return True

    async def _async_apply(self, equipment_id: str, initiator: str, mode: str) -> None:
        snapshot = self._coordinator.data
        if not self._coordinator.last_update_success:
            raise HomeAssistantError("Equipment data is unavailable")

        models = [
            model for model in build_equipment_models(snapshot, self._definitions)
            if model.equipment_id == equipment_id
        ]
        if len(models) != 1:
            raise HomeAssistantError("Equipment membership is ambiguous")
        model = models[0]
        if any(
            get_equipment_parent_id(device_id, self._definitions) != equipment_id
            for device_id in model.device_ids
        ):
            raise HomeAssistantError("Equipment membership overlaps another group")

        zones = {
            f"{device.id}:{zone.id}": zone
            for device in model.devices
            for zone in device.zones
            if not zone.is_command_only
        }
        members = {member.key: member for member in model.zones}
        if initiator not in zones or not members[initiator].available:
            raise HomeAssistantError("The initiating thermostat is unavailable")

        pending = self._pending.get(equipment_id)
        if pending is not None:
            observed = snapshot is not pending.snapshot and all(
                key in zones and members[key].available and zones[key].mode == pending.mode
                for key in pending.targets
            )
            if observed:
                del self._pending[equipment_id]
            elif snapshot is not pending.snapshot and all(
                key in zones and members[key].available for key in pending.targets
            ):
                del self._pending[equipment_id]
                raise HomeAssistantError(
                    "The previous mode request was not fully observed. Review the current modes before retrying"
                )
            elif mode == pending.mode and not pending.uncertain and initiator in pending.targets:
                return
            else:
                raise HomeAssistantError("Waiting for a fresh equipment mode snapshot")

        targets = [initiator]
        if mode in _SHARED_MODES:
            if model.missing_device_ids or any(
                not device.zones_fresh or not device.parameters_fresh
                or device.connection_state != "Connected" or not device.zones
                for device in model.devices
            ):
                raise HomeAssistantError("Equipment zone membership is unavailable")
            if any(member.climate_entity_id for member in model.zones):
                raise HomeAssistantError("Equipment has a thermostat with unverified write ownership")
            if any(zones[key].mode not in supported_zone_modes(zones[key]) for key in zones):
                raise HomeAssistantError("An equipment thermostat has an unknown current mode")
            targets.extend(key for key, zone in zones.items() if key != initiator and zone.mode != "off")

        if any(mode not in supported_zone_modes(zones[key]) for key in targets):
            raise HomeAssistantError("The requested mode is unsupported by a target thermostat")

        targets = [key for key in targets if zones[key].mode != mode]
        if not targets:
            return

        pending = PendingMode(snapshot, set(), mode)
        self._pending[equipment_id] = pending
        for key in targets:
            if self._coordinator.data is not snapshot or not self._coordinator.last_update_success:
                if not pending.targets:
                    del self._pending[equipment_id]
                else:
                    pending.uncertain = True
                raise HomeAssistantError("Equipment data changed during mode dispatch. Review the next snapshot")
            zone = zones[key]
            pending.targets.add(key)
            try:
                acknowledged = await zone.device.system.api.patch_zone_property(
                    zone.device.id, str(zone.id), "mode", mode
                )
                if not acknowledged:
                    raise HomeAssistantError("The API did not acknowledge the write")
            except asyncio.CancelledError:
                pending.uncertain = True
                raise
            except Exception as err:
                pending.uncertain = True
                raise HomeAssistantError(
                    "Equipment mode dispatch stopped after a failed or uncertain write. Review the next snapshot"
                ) from err
        # The normal coordinator refresh is authoritative. Keep cached telemetry
        # unchanged after transport acknowledgment.
