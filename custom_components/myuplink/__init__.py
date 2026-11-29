"""The myUplink integration."""

from __future__ import annotations

import asyncio
from datetime import timedelta
from http import HTTPStatus
import logging

import aiohttp
import jwt

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_SCAN_INTERVAL
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed, ConfigEntryNotReady
from homeassistant.helpers import aiohttp_client, config_entry_oauth2_flow
from homeassistant.helpers.device_registry import DeviceEntry
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import AsyncConfigEntryAuth, MyUplink
from .const import DEFAULT_SCAN_INTERVAL, PLATFORMS, SCOPES
from .frontend import async_register_frontend
from .services import async_setup_services, async_unload_services

_LOGGER = logging.getLogger(__name__)
_REFRESH_TIMEOUT_SECONDS = 180


def _raise_api_update_error(err: aiohttp.ClientResponseError) -> None:
    """Map API status codes to Home Assistant coordinator/auth failures."""
    if err.status in (HTTPStatus.UNAUTHORIZED, HTTPStatus.FORBIDDEN):
        raise ConfigEntryAuthFailed from err
    if err.status == HTTPStatus.TOO_MANY_REQUESTS:
        raise UpdateFailed("myUplink API rate limit exceeded (HTTP 429)") from err
    raise UpdateFailed(f"myUplink API returned HTTP {err.status}") from err


def _create_update_method(api: MyUplink):
    """Create the coordinator refresh callback with bounded overall runtime."""
    async def async_update_data():
        try:
            metadata_deadline = (
                asyncio.get_running_loop().time() + _REFRESH_TIMEOUT_SECONDS - 10
            )
            async with asyncio.timeout(_REFRESH_TIMEOUT_SECONDS):
                return await api.get_systems(metadata_deadline)
        except aiohttp.ClientResponseError as err:
            _raise_api_update_error(err)
        except aiohttp.ClientError as err:
            raise UpdateFailed(f"Error communicating with API: {err}") from err

    return async_update_data


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up myUplink from a config entry."""
    await async_register_frontend(hass)
    implementation = (
        await config_entry_oauth2_flow.async_get_config_entry_implementation(
            hass, entry
        )
    )

    session = config_entry_oauth2_flow.OAuth2Session(hass, entry, implementation)
    auth = AsyncConfigEntryAuth(aiohttp_client.async_get_clientsession(hass), session)

    try:
        await auth.async_get_access_token()
    except aiohttp.ClientResponseError as err:
        _LOGGER.debug("API error: %s (%s)", err.code, err.message)
        if err.code in (HTTPStatus.UNAUTHORIZED, HTTPStatus.FORBIDDEN):
            raise ConfigEntryAuthFailed from err
        raise ConfigEntryNotReady from err
    except aiohttp.ClientError as err:
        raise ConfigEntryNotReady from err

    if set(entry.data["token"]["scope"].split(" ")) != set(SCOPES):
        raise ConfigEntryAuthFailed

    api = MyUplink(auth, f"{hass.config.language}-{hass.config.country}", entry)

    scan_interval = entry.options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)
    _LOGGER.debug(
        "Initialize coordinator with %d seconds update interval", scan_interval
    )

    coordinator = DataUpdateCoordinator(
        hass,
        _LOGGER,
        name="myUplink",
        update_method=_create_update_method(api),
        update_interval=timedelta(seconds=scan_interval),
    )
    await coordinator.async_config_entry_first_refresh()

    entry.runtime_data = coordinator

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    await async_setup_services(hass)
    entry.async_on_unload(entry.add_update_listener(async_reload_entry))

    return True


async def async_reload_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Reload entity provisioning after local equipment options change."""
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a config entry."""
    if unload_ok := await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        await async_unload_services(hass)

    return unload_ok


async def async_migrate_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Migrate old entry."""
    _LOGGER.debug("Migrating from version %s.%s", entry.version, entry.minor_version)

    if entry.version == 1 and entry.minor_version == 1:
        token = jwt.decode(
            entry.data["token"]["access_token"], options={"verify_signature": False}
        )
        hass.config_entries.async_update_entry(
            entry, unique_id=token["sub"], minor_version=2
        )

    _LOGGER.info(
        "Migration to version %s.%s successful", entry.version, entry.minor_version
    )

    return True


async def async_remove_config_entry_device(
    hass: HomeAssistant, config_entry: ConfigEntry, device_entry: DeviceEntry
) -> bool:
    """Remove a config entry from a device."""
    return True
