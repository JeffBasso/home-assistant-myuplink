"""Coordinate Heat/Cool writes for explicitly associated native zones."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from dataclasses import dataclass, field

from homeassistant.core import callback
from homeassistant.exceptions import HomeAssistantError

from .api import Zone
from .equipment_model import build_equipment_models, get_equipment_parent_id

_MIN_ACK_SECONDS = 30
_SHARED_MODES = frozenset({"heat", "cool"})


def supported_zone_modes(zone: Zone) -> set[str]:
    """Return explicitly advertised modes."""
    return {mode.strip().lower() for mode in (zone.supported_modes or "").split(",")}


@dataclass
class PendingMode:
    """Track dispatched writes until a later coordinator snapshot observes them."""

    snapshot: list
    planned: set[str]
    mode: str
    targets: set[str] = field(default_factory=set)
    uncertain: bool = False
    dispatched: bool = False
    timer: asyncio.TimerHandle | None = None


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
        self._status: dict[str, dict] = {}
        self._expired: dict[str, list] = {}
        self._status_listeners: set[Callable[[], None]] = set()
        self._remove_listener: Callable[[], None] | None = None

    @callback
    def async_add_status_listener(self, update: Callable[[], None]) -> Callable[[], None]:
        """Publish command status without broadcasting a telemetry update."""
        self._status_listeners.add(update)
        return lambda: self._status_listeners.discard(update)

    def _notify_status(self) -> None:
        for listener in tuple(self._status_listeners):
            listener()

    def async_start(self) -> None:
        """Observe scheduled refreshes and publish acknowledgment state."""
        if self._definitions:
            self._remove_listener = self._coordinator.async_add_listener(self.async_observe_snapshot)

    def async_close(self) -> None:
        if self._remove_listener is not None:
            self._remove_listener()
        self._status_listeners.clear()
        for pending in self._pending.values():
            if pending.timer is not None:
                pending.timer.cancel()
        self._pending.clear()

    def status_for_device(self, device_id: str) -> dict | None:
        equipment_id = get_equipment_parent_id(device_id, self._definitions)
        return self._status.get(equipment_id)

    def _set_status(self, equipment_id: str, pending: PendingMode, status: str) -> None:
        self._status[equipment_id] = {
            "status": status,
            "requested_mode": pending.mode,
            "planned_zones": len(pending.planned),
            "attempted_zones": len(pending.targets),
        }

    @callback
    def async_observe_snapshot(self) -> None:
        """Observe responses only. A refresh can never initiate a write."""
        snapshot = self._coordinator.data
        if not self._coordinator.last_update_success or not self._pending:
            return
        models = {
            model.equipment_id: model
            for model in build_equipment_models(snapshot, self._definitions)
        }
        for equipment_id, pending in list(self._pending.items()):
            if not pending.dispatched or snapshot is pending.snapshot:
                continue
            model = models.get(equipment_id)
            if model is None:
                continue
            observed = {member.key: member.mode for member in model.zones if member.available}
            if all(observed.get(key) == pending.mode for key in pending.planned):
                self._finish(equipment_id, pending, "confirmed")
            elif pending.uncertain and pending.planned <= observed.keys():
                self._finish(equipment_id, pending, "partial_or_conflicting")

    def _finish(self, equipment_id: str, pending: PendingMode, status: str) -> None:
        if pending.timer is not None:
            pending.timer.cancel()
        del self._pending[equipment_id]
        self._set_status(equipment_id, pending, status)

    def _expire(self, equipment_id: str, pending: PendingMode) -> None:
        if self._pending.get(equipment_id) is pending:
            self._expired[equipment_id] = self._coordinator.data
            self._finish(equipment_id, pending, "expired")
            self._notify_status()

    def _await_observation(self, equipment_id: str, pending: PendingMode) -> None:
        pending.dispatched = True
        interval = getattr(self._coordinator, "update_interval", None)
        seconds = interval.total_seconds() if interval is not None else _MIN_ACK_SECONDS
        pending.timer = asyncio.get_running_loop().call_later(
            max(_MIN_ACK_SECONDS, seconds * 2 + 30), self._expire, equipment_id, pending
        )
        self._set_status(
            equipment_id, pending, "uncertain" if pending.uncertain else "awaiting_telemetry"
        )
        self.async_observe_snapshot()
        self._notify_status()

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

        self.async_observe_snapshot()
        if self._expired.get(equipment_id) is snapshot:
            raise HomeAssistantError("Waiting for a fresh equipment mode snapshot after expiration")
        self._expired.pop(equipment_id, None)
        pending = self._pending.get(equipment_id)
        if pending is not None:
            if mode == pending.mode and not pending.uncertain and initiator in pending.planned:
                return
            raise HomeAssistantError("Waiting for a fresh equipment mode snapshot")

        targets = [initiator]
        if mode in _SHARED_MODES:
            if model.missing_device_ids or any(
                not device.zones_fresh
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

        pending = PendingMode(snapshot, set(targets), mode)
        self._pending[equipment_id] = pending
        try:
            for key in targets:
                if self._coordinator.data is not snapshot or not self._coordinator.last_update_success:
                    raise HomeAssistantError(
                        "Equipment data changed during mode dispatch. Review the next snapshot"
                    )
                zone = zones[key]
                pending.targets.add(key)
                try:
                    acknowledged = await zone.device.system.api.patch_zone_property(
                        zone.device.id, str(zone.id), "mode", mode
                    )
                    if not acknowledged:
                        raise HomeAssistantError("The API did not acknowledge the write")
                except asyncio.CancelledError:
                    raise
                except Exception as err:
                    raise HomeAssistantError(
                        "Equipment mode dispatch stopped after a failed or uncertain write. Review the next snapshot"
                    ) from err
        except (HomeAssistantError, asyncio.CancelledError):
            pending.uncertain = True
            raise
        finally:
            if self._pending.get(equipment_id) is pending:
                if pending.targets:
                    self._await_observation(equipment_id, pending)
                else:
                    del self._pending[equipment_id]
