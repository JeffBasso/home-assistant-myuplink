"""Support for myUplink sensors."""

from __future__ import annotations

from math import isfinite

from homeassistant.components.water_heater import (
    WaterHeaterEntity,
    WaterHeaterEntityFeature,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import UnitOfTemperature
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator

from .api import Device, System
from .const import WATER_HEATERS
from .entity import MyUplinkDeviceEntity

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    """Set up the platform entities."""

    coordinator = entry.runtime_data
    entities: list[WaterHeaterEntity] = []

    for system in coordinator.data:
        system: System
        for device in system.devices:
            device: Device
            if device.name[:7] in WATER_HEATERS:
                entities.append(MyUplinkWaterHeaterEntity(coordinator, device))

    async_add_entities(entities)


class MyUplinkWaterHeaterEntity(MyUplinkDeviceEntity, WaterHeaterEntity):
    """Native water heater backed by documented product point mappings."""

    def __init__(self, coordinator: DataUpdateCoordinator, device: Device) -> None:
        super().__init__(coordinator, device)
        self._update_from_parameters()

    @property
    def available(self) -> bool:
        """Report only fresh native telemetry."""
        return (
            super().available
            and self._device.connection_state == "Connected"
            and self._device.parameters_fresh
            and any(parameter.id in (527, 528, 406) for parameter in self._device.parameters)
        )

    def _update_from_parameters(self) -> None:
        """Populate each point independently and expose verified write capabilities."""
        parameters = {parameter.id: parameter for parameter in self._device.parameters}
        target = parameters.get(527)
        current = parameters.get(528)
        differential = parameters.get(516)
        operation = parameters.get(406)
        operation_setter = parameters.get(500)

        self._attr_temperature_unit = UnitOfTemperature.CELSIUS
        self._attr_current_temperature = current.value if current else None
        self._attr_target_temperature = target.value if target else None
        self._attr_target_temperature_high = self._attr_target_temperature
        self._attr_target_temperature_low = None
        if target and target.value is not None and differential and differential.value is not None:
            self._attr_target_temperature_low = target.value - differential.value
        self._attr_current_operation = operation.string_value if operation else None

        minimum = target.min_value if target else None
        maximum = target.max_value if target else None
        self._target_limits = None
        if minimum is not None and maximum is not None:
            minimum *= target.scale_value
            maximum *= target.scale_value
            if isfinite(minimum) and isfinite(maximum) and minimum < maximum:
                self._target_limits = (minimum, maximum)

        self._operation_values = {}
        if operation_setter:
            for option in operation_setter.enum_values or ():
                text, value = option.get("text"), option.get("value")
                if not isinstance(text, str) or not text or value is None:
                    continue
                if text in self._operation_values:
                    self._operation_values = {}
                    break
                self._operation_values[text] = value
        self._attr_operation_list = list(self._operation_values)
        self._attr_supported_features = WaterHeaterEntityFeature(0)
        if self._target_limits and target.is_writable:
            self._attr_min_temp, self._attr_max_temp = self._target_limits
            self._attr_supported_features |= WaterHeaterEntityFeature.TARGET_TEMPERATURE
        if self._operation_values and operation_setter.is_writable:
            self._attr_supported_features |= WaterHeaterEntityFeature.OPERATION_MODE

    async def async_set_temperature(
        self, temperature: float, entity_id: str | None = None
    ) -> None:
        """Write the supported native target for this water heater."""
        if not self.available or not self._target_limits:
            raise HomeAssistantError("Native water heater target is unavailable")
        minimum, maximum = self._target_limits
        if not isfinite(temperature) or not minimum <= temperature <= maximum:
            raise HomeAssistantError("Water heater target is outside the native range")
        await self._async_write_parameter(527, temperature)

    async def async_set_operation_mode(self, operation_mode: str) -> None:
        """Write an advertised native operation mode."""
        if not self.available or operation_mode not in self._operation_values:
            raise HomeAssistantError("Native water heater operation is unavailable or unsupported")
        await self._async_write_parameter(500, self._operation_values[operation_mode])

    async def _async_write_parameter(self, parameter_id: int, value: float | str) -> None:
        """Delegate an eligible write to the existing myUplink write path."""
        for parameter in self._device.parameters:
            if parameter.id == parameter_id and parameter.is_writable:
                await parameter.update_parameter(value)
                return
        raise HomeAssistantError("Native water heater parameter is read-only")

    @callback
    def _handle_coordinator_update(self) -> None:
        """Handle updated data from the coordinator."""
        for system in self.coordinator.data:
            for device in system.devices:
                if device.id == self._device.id:
                    super()._update_from_device(device)
                    self._update_from_parameters()

        super().async_write_ha_state()
