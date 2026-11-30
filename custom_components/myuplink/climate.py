"""Support for myUplink climate entities."""

from __future__ import annotations

from math import isfinite
from typing import Any

from homeassistant.components.climate import (
    ClimateEntity,
    ClimateEntityFeature,
    HVACMode,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import ATTR_TEMPERATURE, UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .api import Device, System, Zone
from .const import CONF_EQUIPMENT_GROUPS, DOMAIN
from .entity import MyUplinkZoneEntity
from .equipment_mode import EquipmentModeCoordinator
from .equipment_model import get_zone_climate_bindings

THERMOSTAT_MODE_MAP: dict[str, HVACMode] = {
    "off": HVACMode.OFF,
    "auto": HVACMode.AUTO,
    "heat": HVACMode.HEAT,
    "cool": HVACMode.COOL,
    "heatcool": HVACMode.HEAT_COOL,
}
THERMOSTAT_MODE_MAP_INVERTED: dict[HVACMode, str] = {
    HVACMode.OFF: "off",
    HVACMode.AUTO: "auto",
    HVACMode.HEAT: "heat",
    HVACMode.COOL: "cool",
    HVACMode.HEAT_COOL: "heatcool",
}


_SETPOINT_PROPERTIES = {"heat": "setpointHeat", "cool": "setpointCool", "heatcool": "setpoint"}


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    """Set up the climate platform entities."""

    coordinator = entry.runtime_data
    entities: list[ClimateEntity] = []
    definitions = entry.options.get(CONF_EQUIPMENT_GROUPS, [])
    bound_zones = get_zone_climate_bindings(definitions)
    equipment_modes = EquipmentModeCoordinator(coordinator, definitions)
    equipment_modes.async_start()
    entry.async_on_unload(equipment_modes.async_close)

    for system in coordinator.data:
        system: System
        for device in system.devices:
            device: Device
            for zone in device.zones:
                zone: Zone
                if (
                    not zone.is_command_only
                    and f"{device.id}:{zone.id}" not in bound_zones
                ):
                    entities.append(
                        MyUplinkZoneClimateEntity(coordinator, device, zone, equipment_modes)
                    )

    async_add_entities(entities)


class MyUplinkZoneClimateEntity(MyUplinkZoneEntity, ClimateEntity):
    """Representation a myUplink smart home zone climate entity."""

    def __init__(self, coordinator, device, zone, equipment_modes=None) -> None:
        super().__init__(coordinator, device, zone)
        self._equipment_modes = equipment_modes

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        if self._equipment_modes is not None:
            self.async_on_remove(
                self._equipment_modes.async_add_status_listener(self.async_write_ha_state)
            )

    @property
    def extra_state_attributes(self) -> dict | None:
        if self._equipment_modes is not None:
            status = self._equipment_modes.status_for_device(self._device.id)
            if status is not None:
                return {"equipment_mode_request": status}
        return None

    def _update_from_zone(self, zone: Zone) -> None:
        """Update attrs from zone."""
        super()._update_from_zone(zone)

        self._attr_name = zone.name
        self._attr_unique_id = f"{DOMAIN}_{self._device.id}_{zone.id}_thermostat"

        self._attr_hvac_mode = THERMOSTAT_MODE_MAP.get(zone.mode)
        self._attr_hvac_modes = [
            THERMOSTAT_MODE_MAP[mode]
            for value in (zone.supported_modes or "").split(",")
            if (mode := value.strip().lower()) in THERMOSTAT_MODE_MAP
        ]
        if not self._attr_hvac_modes and self._attr_hvac_mode is not None:
            self._attr_hvac_modes = [self._attr_hvac_mode]

        self._attr_current_temperature = zone.temperature
        if zone.is_celsius:
            self._attr_temperature_unit = UnitOfTemperature.CELSIUS
        else:
            self._attr_temperature_unit = UnitOfTemperature.FAHRENHEIT

        self._attr_current_humidity = zone.indoor_humidity or None
        self._attr_target_temperature = {
            "heat": zone.setpoint_heating,
            "cool": zone.setpoint_cooling,
        }.get(zone.mode)
        if self._attr_target_temperature is None:
            self._attr_target_temperature = zone.setpoint
        minimum, maximum = zone.setpoint_range_min, zone.setpoint_range_max
        self._attr_supported_features = ClimateEntityFeature(0)
        if (
            zone.mode in _SETPOINT_PROPERTIES
            and self._attr_target_temperature is not None
            and minimum is not None and maximum is not None and minimum < maximum
        ):
            self._attr_min_temp, self._attr_max_temp = minimum, maximum
            self._attr_supported_features = ClimateEntityFeature.TARGET_TEMPERATURE

    async def async_set_temperature(self, **kwargs: Any) -> None:
        """Set new target temperature."""
        if not self.available or not self._attr_supported_features & ClimateEntityFeature.TARGET_TEMPERATURE:
            raise HomeAssistantError("No current writable temperature target")
        temperature = float(kwargs[ATTR_TEMPERATURE])
        if not isfinite(temperature) or not self._attr_min_temp <= temperature <= self._attr_max_temp:
            raise HomeAssistantError("Thermostat target is outside the native range")
        await self._zone.update_zone_property(_SETPOINT_PROPERTIES[self._zone.mode], temperature)
        self._attr_target_temperature = temperature
        self.async_write_ha_state()

    async def async_set_hvac_mode(self, hvac_mode: HVACMode) -> None:
        """Set new target hvac mode."""
        mode = THERMOSTAT_MODE_MAP_INVERTED.get(hvac_mode)
        if mode is None:
            raise HomeAssistantError("Unsupported thermostat mode")
        if self._equipment_modes is not None and await self._equipment_modes.async_set_mode(
            self._device.id, self._zone.id, mode
        ):
            return
        await self._zone.update_zone_property("mode", mode)
        self._update_from_zone(self._zone)
        self.async_write_ha_state()
