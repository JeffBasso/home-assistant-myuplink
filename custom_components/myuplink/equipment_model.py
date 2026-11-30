"""Capability-driven ClimateMaster equipment model built from coordinator data."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .api import Device, Parameter, System, Zone

# Values are native myUplink parameter IDs observed in the Glen Ellyn inventory.
# Presence in the current coordinator data is required before a capability is exposed.
PARAMETER_CAPABILITIES: dict[int, str] = {
    960130: "operating_mode",
    960422: "unit_capacity",
    960433: "central_blower_speed",
    960430: "leaving_air_temperature",
    960442: "loop_flow",
    960445: "loop_entering_temperature",
    960446: "loop_leaving_temperature",
    960447: "loop_water_pressure",
    800145: "dhw_target",
    800150: "dhw_mode",
    800148: "dhw_efficiency_mode",
    800457: "dhw_upper_temperature",
    800458: "dhw_lower_temperature",
    160142: "dhw_activity",
    160114: "zone_temperature",
    160127: "zone_humidity",
    160118: "zone_mode",
    160121: "heating_setpoint",
    160122: "cooling_setpoint",
    160131: "humidification_setpoint",
    160132: "dehumidification_setpoint",
    160136: "fan_setting",
    160139: "zone_hvac_status",
    160140: "humidity_activity",
    160141: "fan_activity",
}


@dataclass(frozen=True)
class ZoneMember:
    """A discovered Smart Home Zone and its optional HA climate binding."""

    key: str
    device_id: str
    zone_id: str
    name: str
    climate_entity_id: str | None
    available: bool
    capabilities: frozenset[str]
    mode: str | None
    temperature: float | None
    humidity: float | None
    setpoint: float | None
    heating_setpoint: float | None
    cooling_setpoint: float | None
    temperature_unit: str
    supported_modes: tuple[str, ...]
    writable_modes: tuple[str, ...]


@dataclass(frozen=True)
class EquipmentModel:
    """Resolved HVAC Equipment Device membership and live coordinator snapshot."""

    equipment_id: str
    name: str
    equipment_type: str
    device_ids: tuple[str, ...]
    devices: tuple[Device, ...]
    missing_device_ids: tuple[str, ...]
    zones: tuple[ZoneMember, ...]
    capabilities: frozenset[str]
    parameter_sources: dict[int, tuple[Device, Parameter]]
    firmware_versions: dict[str, str]
    available_device_ids: tuple[str, ...]
    unavailable_device_ids: tuple[str, ...]

    @property
    def availability(self) -> str:
        """Return the model's current communication state."""
        if not self.available_device_ids:
            return "unavailable"
        if self.unavailable_device_ids or self.missing_device_ids:
            return "partial"
        return "online"

    @property
    def is_available(self) -> bool:
        """Return whether any configured equipment device has fresh telemetry."""
        return bool(self.available_device_ids)


def _coordinator_devices(data: list[System]) -> dict[str, Device]:
    """Index already-fetched devices; this function never requests data."""
    return {
        device.id: device
        for system in data
        for device in system.devices
    }


def _group_capabilities(
    parameter_sources: dict[int, tuple[Device, Parameter]],
    zones: tuple[ZoneMember, ...],
) -> frozenset[str]:
    """Expose only fresh unambiguous equipment points and discovered zone features."""
    capabilities: set[str] = {
        capability
        for parameter_id in parameter_sources
        if (capability := PARAMETER_CAPABILITIES.get(parameter_id))
    }
    if zones:
        capabilities.update(set().union(*(zone.capabilities for zone in zones)))

    if any(name in capabilities for name in ("heating_setpoint", "cooling_setpoint")):
        capabilities.add("thermostat_temperature_control")
    if any(name in capabilities for name in ("dhw_target", "dhw_mode", "dhw_activity")):
        capabilities.add("domestic_hot_water")
    return frozenset(capabilities)


def build_equipment_models(
    coordinator_data: list[System], definitions: list[dict[str, Any]] | tuple[dict[str, Any], ...]
) -> tuple[EquipmentModel, ...]:
    """Resolve only user-confirmed groups against the current cached coordinator snapshot.

    A missing configured device remains part of the model and is reported as missing;
    it is never silently dropped or re-associated by name or point overlap.
    """
    index = _coordinator_devices(coordinator_data)
    models: list[EquipmentModel] = []

    for definition in definitions:
        if not isinstance(definition, dict):
            continue
        equipment_id = str(definition.get("id", "")).strip()
        name = str(definition.get("name", "")).strip()
        device_ids = tuple(dict.fromkeys(
            str(device_id).strip()
            for device_id in definition.get("device_ids", ())
            if str(device_id).strip()
        ))
        if not equipment_id or not name or not device_ids:
            continue

        devices = tuple(index[device_id] for device_id in device_ids if device_id in index)
        missing = tuple(device_id for device_id in device_ids if device_id not in index)
        configured_bindings = definition.get("zone_bindings", {})
        if not isinstance(configured_bindings, dict):
            configured_bindings = {}

        zones: list[ZoneMember] = []
        for device in devices:
            for zone in device.zones:
                key = f"{device.id}:{zone.id}"
                zone_caps: set[str] = set()
                modes = (zone.supported_modes or "").lower().replace(" ", "").split(",")
                if "heat" in modes or zone.mode == "heat":
                    zone_caps.add("heating")
                if "cool" in modes or zone.mode == "cool":
                    zone_caps.add("cooling")
                if zone.temperature is not None:
                    zone_caps.add("room_temperature")
                if zone.indoor_humidity is not None:
                    zone_caps.add("room_humidity")
                if zone.setpoint is not None or zone.setpoint_heating is not None or zone.setpoint_cooling is not None:
                    zone_caps.add("temperature_target")
                zones.append(
                    ZoneMember(
                        key=key,
                        device_id=device.id,
                        zone_id=str(zone.id),
                        name=zone.name,
                        climate_entity_id=(
                            str(configured_bindings[key])
                            if configured_bindings.get(key)
                            else None
                        ),
                        available=(
                            device.connection_state == "Connected"
                            and device.zones_fresh
                        ),
                        capabilities=frozenset(zone_caps),
                        mode=zone.mode,
                        temperature=zone.temperature,
                        humidity=zone.indoor_humidity,
                        setpoint=(
                            zone.setpoint_heating if zone.mode == "heat"
                            else zone.setpoint_cooling if zone.mode == "cool"
                            else zone.setpoint
                        ),
                        heating_setpoint=zone.setpoint_heating,
                        cooling_setpoint=zone.setpoint_cooling,
                        temperature_unit="°C" if zone.is_celsius else "°F",
                        supported_modes=tuple(sorted({mode for mode in modes if mode})),
                        writable_modes=tuple(sorted({mode for mode in modes if mode}))
                        if not getattr(zone, "is_command_only", False)
                        and not configured_bindings.get(key) else (),
                    )
                )

        parameter_sources: dict[int, tuple[Device, Parameter]] = {}
        source_overrides = definition.get("parameter_sources", {})
        if not isinstance(source_overrides, dict):
            source_overrides = {}
        by_id: dict[int, list[tuple[Device, Parameter]]] = {}
        for device in devices:
            if not device.parameters_fresh or device.connection_state != "Connected":
                continue
            for parameter in device.parameters:
                by_id.setdefault(parameter.id, []).append((device, parameter))

        for parameter_id, sources in by_id.items():
            override = source_overrides.get(str(parameter_id))
            if override:
                selected = next((source for source in sources if source[0].id == override), None)
                if selected:
                    parameter_sources[parameter_id] = selected
            elif len(sources) == 1:
                parameter_sources[parameter_id] = sources[0]
            # Ambiguous duplicated point ownership is intentionally not guessed.

        available_ids = tuple(
            device.id for device in devices
            if device.connection_state == "Connected" and device.parameters_fresh
        )
        unavailable_ids = tuple(device_id for device_id in device_ids if device_id not in available_ids)
        zone_tuple = tuple(zones)
        capabilities = set(_group_capabilities(parameter_sources, zone_tuple))

        firmware = {
            device.id: device.firmware_info.current_version
            for device in devices
            if device.firmware_fresh
            and device.firmware_info is not None
            and device.firmware_info.current_version
        }
        models.append(
            EquipmentModel(
                equipment_id=equipment_id,
                name=name,
                equipment_type=str(definition.get("equipment_type", "geothermal_hvac")),
                device_ids=device_ids,
                devices=devices,
                missing_device_ids=missing,
                zones=zone_tuple,
                capabilities=frozenset(capabilities),
                parameter_sources=parameter_sources,
                firmware_versions=firmware,
                available_device_ids=available_ids,
                unavailable_device_ids=unavailable_ids,
            )
        )

    return tuple(models)


def get_equipment_parent_id(
    device_id: str,
    definitions: list[dict[str, Any]] | tuple[dict[str, Any], ...],
) -> str | None:
    """Return a parent equipment id only for unique explicit device membership."""
    matches = [
        str(definition.get("id"))
        for definition in definitions
        if isinstance(definition, dict)
        and definition.get("id")
        and device_id in {str(item) for item in definition.get("device_ids", ())}
    ]
    return matches[0] if len(matches) == 1 else None


def get_zone_climate_bindings(
    definitions: list[dict[str, Any]] | tuple[dict[str, Any], ...]
) -> dict[str, str]:
    """Return explicitly confirmed zone-to-climate entity bindings."""
    result: dict[str, str] = {}
    for definition in definitions:
        bindings = definition.get("zone_bindings", {}) if isinstance(definition, dict) else {}
        if isinstance(bindings, dict):
            for key, entity_id in bindings.items():
                if isinstance(entity_id, str) and entity_id.startswith("climate."):
                    result[str(key)] = entity_id
    return result
