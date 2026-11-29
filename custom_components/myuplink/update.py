"""Support for myUplink update platform."""

from __future__ import annotations

from homeassistant.components.update import UpdateDeviceClass, UpdateEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .api import Device, System
from .const import CONF_FETCH_FIRMWARE, DOMAIN
from .entity import MyUplinkDeviceEntity

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    """Set up update platform entities."""

    coordinator = entry.runtime_data
    entities: list[UpdateEntity] = []

    if entry.options.get(CONF_FETCH_FIRMWARE, True):
        for system in coordinator.data:
            system: System
            [
                entities.append(MyUplinkUpdateEntity(coordinator, device))
                for device in system.devices
            ]

    async_add_entities(entities)


class MyUplinkUpdateEntity(MyUplinkDeviceEntity, UpdateEntity):
    """Representation of a myUplink update entity."""

    _attr_device_class = UpdateDeviceClass.FIRMWARE
    _attr_has_entity_name = True

    def _update_from_device(self, device: Device) -> None:
        """Update attrs from device."""
        super()._update_from_device(device)

        self._attr_translation_key = f"{DOMAIN}_firmware"
        self._attr_unique_id = f"{DOMAIN}_{device.id}_firmware"

    @property
    def available(self) -> bool:
        """Avoid presenting expired firmware metadata as live."""
        return super().available and self._device.firmware_fresh

    @property
    def extra_state_attributes(self) -> dict:
        """Expose freshness separately from the cached version."""
        fetched = self._device.firmware_fetched_at
        return {"firmware_fetched_at": fetched.isoformat() if fetched else None}

    @property
    def installed_version(self) -> str | None:
        """Version installed and in use."""
        info = self._device.firmware_info
        return info.current_version if info else None

    @property
    def latest_version(self) -> str | None:
        """Latest version available for install."""
        info = self._device.firmware_info
        return info.desired_version if info else None
