"""Native entities for confirmed ClimateMaster Equipment Models."""

from __future__ import annotations

from math import isfinite
from typing import Any

from homeassistant.components.sensor import SensorEntity, SensorStateClass
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import PERCENTAGE, UnitOfTemperature
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.entity import DeviceInfo
from homeassistant.helpers.storage import Store
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity, DataUpdateCoordinator

from .api import Device, Parameter, System
from .const import CONF_EQUIPMENT_GROUPS, DOMAIN
from .equipment_model import EquipmentModel, build_equipment_models

POINT_NAMES: dict[int, str] = {
    960130: "Operating mode",
    960422: "System utilization",
    960433: "Central blower speed",
    960430: "Leaving air temperature",
    960442: "Loop flow rate",
    960445: "Entering water temperature",
    960446: "Leaving water temperature",
    960447: "Loop water pressure",
    800145: "DHW temperature target",
    800150: "DHW mode",
    800148: "DHW efficiency mode",
    800457: "DHW upper water temperature",
    800458: "DHW lower water temperature",
    160142: "DHW heating activity",
}


_LOOP_TEMPERATURE_POINTS = (960445, 960446)


def loop_temperature_difference(model: EquipmentModel | None) -> dict[str, Any] | None:
    """Calculate the loop differential only from usable native temperature points."""
    if model is None:
        return None
    entering, leaving = (model.parameter_sources.get(point) for point in _LOOP_TEMPERATURE_POINTS)
    if entering is None or leaving is None:
        return None
    in_device, in_point = entering
    out_device, out_point = leaving
    values = (in_point.value, out_point.value)
    if (
        not in_device.parameters_fresh or not out_device.parameters_fresh
        or in_point.unit != out_point.unit
        or in_point.unit not in (UnitOfTemperature.CELSIUS, UnitOfTemperature.FAHRENHEIT)
        or not all(isinstance(value, (int, float)) and not isinstance(value, bool) and isfinite(value) for value in values)
    ):
        return None
    return {
        "value": round(values[0] - values[1], 3),
        "unit": in_point.unit,
        "measurement_kind": "calculated",
        "formula": "entering_water_temperature - leaving_water_temperature",
        "source_parameter_ids": list(_LOOP_TEMPERATURE_POINTS),
        "source_device_ids": [in_device.id, out_device.id],
        "source_timestamps": [in_point.timestamp, out_point.timestamp],
        "freshness": "fresh",
    }


async def async_setup_equipment_entities(
    hass: HomeAssistant,
    entry: ConfigEntry,
    coordinator: DataUpdateCoordinator,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Add parent HVAC Equipment Device entities from the existing coordinator."""
    models = build_equipment_models(
        coordinator.data, entry.options.get(CONF_EQUIPMENT_GROUPS, [])
    )
    entities: list[SensorEntity] = []
    for model in models:
        entities.append(EquipmentModelSensor(coordinator, entry, model.equipment_id))
        for parameter_id, (device, parameter) in model.parameter_sources.items():
            if parameter_id in POINT_NAMES:
                entities.append(
                    EquipmentMeasurementSensor(
                        coordinator, entry, model.equipment_id, parameter_id
                    )
                )
        if 960445 in model.parameter_sources and 960446 in model.parameter_sources:
            entities.append(
                EquipmentLoopDeltaSensor(coordinator, entry, model.equipment_id)
            )
    async_add_entities(entities)


class _EquipmentCoordinatorEntity(CoordinatorEntity[DataUpdateCoordinator]):
    """Base entity which refreshes its model view from the coordinator snapshot."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: DataUpdateCoordinator,
        entry: ConfigEntry,
        equipment_id: str,
    ) -> None:
        super().__init__(coordinator)
        self._entry = entry
        self._equipment_id = equipment_id
        self._model: EquipmentModel | None = None
        self._refresh_model()

    @property
    def device_info(self) -> DeviceInfo:
        """Return the stable parent HVAC Equipment Device."""
        model = self._model
        definition = next(
            (
                item for item in self._entry.options.get(CONF_EQUIPMENT_GROUPS, [])
                if isinstance(item, dict) and item.get("id") == self._equipment_id
            ),
            {},
        )
        return DeviceInfo(
            identifiers={(DOMAIN, f"equipment_{self._equipment_id}")},
            name=str(definition.get("name", self._equipment_id)),
            model=str(definition.get("equipment_type", "HVAC equipment")),
        )

    def _refresh_model(self) -> None:
        """Rebuild membership from the latest in-memory coordinator data."""
        self._model = next(
            (
                model
                for model in build_equipment_models(
                    self.coordinator.data,
                    self._entry.options.get(CONF_EQUIPMENT_GROUPS, []),
                )
                if model.equipment_id == self._equipment_id
            ),
            None,
        )

    @callback
    def _handle_coordinator_update(self) -> None:
        self._refresh_model()
        self.async_write_ha_state()

    @property
    def available(self) -> bool:
        """Report unavailable when no configured member has fresh telemetry."""
        return super().available and bool(self._model and self._model.is_available)


class EquipmentModelSensor(_EquipmentCoordinatorEntity, SensorEntity):
    """Equipment Model summary and dynamic zone membership."""

    _attr_name = "Equipment Model"
    _attr_entity_registry_enabled_default = True

    def __init__(self, coordinator, entry, equipment_id: str) -> None:
        super().__init__(coordinator, entry, equipment_id)
        self._known_zone_modes: dict[str, tuple[str, ...]] = {}
        self._known_points: set[tuple[str, int]] = set()
        self._inventory_store: Store | None = None

    async def async_added_to_hass(self) -> None:
        """Load durable support evidence before exposing the model."""
        self._inventory_store = Store(
            self.hass, 1, f"{DOMAIN}.equipment.{self._entry.entry_id}.{self._equipment_id}"
        )
        if saved := await self._inventory_store.async_load():
            self._known_zone_modes = {
                key: tuple(modes) for key, modes in saved.get("zone_modes", {}).items()
            }
            self._known_points = {
                (device_id, point_id) for device_id, point_id in saved.get("points", [])
            }
        self._refresh_capability_inventory()
        await super().async_added_to_hass()

    async def async_will_remove_from_hass(self) -> None:
        """Save the latest evidence before an options reload."""
        if self._inventory_store is not None:
            await self._inventory_store.async_save(self._inventory_data())
        await super().async_will_remove_from_hass()

    def _inventory_data(self) -> dict:
        return {
            "zone_modes": {key: list(modes) for key, modes in self._known_zone_modes.items()},
            "points": sorted(self._known_points),
        }

    def _refresh_capability_inventory(self) -> None:
        model = self._model
        if model is None:
            return
        before = self._inventory_data()
        members = set(model.device_ids)
        self._known_zone_modes = {
            key: modes for key, modes in self._known_zone_modes.items()
            if key.rsplit(":", 1)[0] in members
        }
        self._known_points = {
            (device_id, point) for device_id, point in self._known_points if device_id in members
        }
        for zone in model.zones:
            if zone.available and zone.supported_modes:
                self._known_zone_modes[zone.key] = zone.supported_modes
        self._known_points.update(
            (device.id, point) for point, (device, _) in model.parameter_sources.items()
            if point in POINT_NAMES
        )
        if self._inventory_store is not None and before != self._inventory_data():
            self._inventory_store.async_delay_save(self._inventory_data, 5)

    @callback
    def _handle_coordinator_update(self) -> None:
        self._refresh_model()
        self._refresh_capability_inventory()
        self.async_write_ha_state()

    @property
    def available(self) -> bool:
        """Expose zone freshness even when equipment measurements are unavailable."""
        return self.coordinator.last_update_success and self._model is not None

    @property
    def unique_id(self) -> str:
        return f"{DOMAIN}_equipment_{self._equipment_id}_model"

    @property
    def native_value(self) -> str | None:
        return self._model.availability if self._model else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        model = self._model
        if model is None:
            return {"equipment_id": self._equipment_id, "freshness": "unavailable"}

        registry = er.async_get(self.hass)
        known_points = {point for _, point in self._known_points}
        zones = [
            {
                "key": zone.key,
                "zone_id": zone.zone_id,
                "device_id": zone.device_id,
                "name": zone.name,
                "climate_entity_id": zone.climate_entity_id or registry.async_get_entity_id(
                    "climate", DOMAIN, f"{DOMAIN}_{zone.device_id}_{zone.zone_id}_thermostat"
                ),
                "available": zone.available,
                "mode": zone.mode,
                "temperature": zone.temperature,
                "humidity": zone.humidity,
                "setpoint": zone.setpoint,
                "heating_setpoint": zone.heating_setpoint,
                "cooling_setpoint": zone.cooling_setpoint,
                "temperature_unit": zone.temperature_unit,
                "activity": None,
                "activity_source": None,
                "capabilities": sorted(zone.capabilities),
                "mode_capabilities": {
                    "readable": list(self._known_zone_modes.get(zone.key, ())),
                    "writable": list(zone.writable_modes) if zone.available else [],
                    "available": zone.available,
                    "unverified": bool(zone.climate_entity_id or not zone.supported_modes),
                },
            }
            for zone in model.zones
        ]
        measurements = {
            str(parameter_id): {
                "value": (
                    parameter.string_value
                    if parameter_id == 960130 and parameter.string_value
                    else parameter.value
                    if parameter.value is not None
                    else parameter.string_value
                ),
                "unit": PERCENTAGE if parameter_id == 960422 and not parameter.unit else parameter.unit,
                "measured_at": parameter.timestamp,
                "source_device_id": device.id,
                "native": True,
                "fresh": device.parameters_fresh,
            }
            for parameter_id, (device, parameter) in model.parameter_sources.items()
        }
        return {
            "equipment_id": model.equipment_id,
            "equipment_name": model.name,
            "equipment_type": model.equipment_type,
            "association_evidence": {
                "equipment": "user_confirmed_device_selection",
                "zones": "native_device_smart_home_zones",
            },
            "device_ids": list(model.device_ids),
            "available_device_ids": list(model.available_device_ids),
            "unavailable_device_ids": list(model.unavailable_device_ids),
            "missing_device_ids": list(model.missing_device_ids),
            "zones": zones,
            "zone_entities": [
                zone["climate_entity_id"]
                for zone in zones
                if zone["climate_entity_id"]
            ],
            "capabilities": sorted(model.capabilities),
            "capability_inventory": {
                "readable_parameter_ids": sorted(known_points),
                "available_parameter_ids": sorted(known_points.intersection(model.parameter_sources)),
                "unverified_parameter_ids": sorted(POINT_NAMES.keys() - known_points),
                "writable_parameter_ids": [],
                "known_zone_modes": self._known_zone_modes.copy(),
            },
            "firmware_versions": model.firmware_versions,
            "measurements": measurements,
            "loop_temperature_difference": loop_temperature_difference(model),
            "freshness": {
                "telemetry": "fresh" if model.available_device_ids else "unavailable",
                "firmware": "fresh" if model.firmware_versions else "not_current",
                "zones": (
                    "fresh"
                    if model.zones and all(zone.available for zone in model.zones)
                    else "partial_or_unavailable"
                ),
            },
        }


class EquipmentMeasurementSensor(_EquipmentCoordinatorEntity, SensorEntity):
    """Expose a native equipment point from its owning iGate device."""

    def __init__(
        self,
        coordinator: DataUpdateCoordinator,
        entry: ConfigEntry,
        equipment_id: str,
        parameter_id: int,
    ) -> None:
        super().__init__(coordinator, entry, equipment_id)
        self._parameter_id = parameter_id
        self._attr_unique_id = (
            f"{DOMAIN}_equipment_{equipment_id}_parameter_{parameter_id}"
        )
        self._attr_name = POINT_NAMES[parameter_id]
        if parameter_id not in (960130, 800150, 800148, 160142):
            self._attr_state_class = SensorStateClass.MEASUREMENT

    @property
    def _source(self) -> tuple[Device, Parameter] | None:
        if self._model is None:
            return None
        return self._model.parameter_sources.get(self._parameter_id)

    @property
    def native_unit_of_measurement(self) -> str | None:
        source = self._source
        if source is None:
            return None
        _, parameter = source
        if self._parameter_id == 960422 and parameter.unit in (None, ""):
            return PERCENTAGE
        return parameter.unit or None

    @property
    def native_value(self) -> str | float | None:
        source = self._source
        if source is None:
            return None
        _, parameter = source
        return parameter.value if parameter.value is not None else parameter.string_value

    @property
    def available(self) -> bool:
        return super().available and self._source is not None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        source = self._source
        if source is None:
            return {
                "measurement_kind": "native",
                "freshness": "unavailable",
                "parameter_id": self._parameter_id,
            }
        device, parameter = source
        return {
            "measurement_kind": "native",
            "freshness": "fresh" if device.parameters_fresh else "stale",
            "parameter_id": self._parameter_id,
            "source_device_id": device.id,
            "source_device_name": device.name,
            "source_timestamp": parameter.timestamp,
        }


class EquipmentLoopDeltaSensor(_EquipmentCoordinatorEntity, SensorEntity):
    """Calculated loop entering-minus-leaving temperature difference."""

    _attr_name = "Loop temperature differential"
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(
        self, coordinator: DataUpdateCoordinator, entry: ConfigEntry, equipment_id: str
    ) -> None:
        super().__init__(coordinator, entry, equipment_id)
        self._attr_unique_id = f"{DOMAIN}_equipment_{equipment_id}_loop_delta"

    @property
    def native_value(self) -> float | None:
        sample = loop_temperature_difference(self._model)
        return sample["value"] if sample else None

    @property
    def native_unit_of_measurement(self) -> str | None:
        sample = loop_temperature_difference(self._model)
        return sample["unit"] if sample else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return loop_temperature_difference(self._model) or {
            "measurement_kind": "calculated",
            "source_parameter_ids": list(_LOOP_TEMPERATURE_POINTS),
            "freshness": "unavailable",
        }
