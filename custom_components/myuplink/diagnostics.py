"""Read-only discovery of myUplink zones from the last coordinator snapshot.

Read only from the integration's already collected coordinator snapshot.
This handler does not call the API, the coordinator refresh, or any service.
"""

from collections.abc import Mapping
import re

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util

from .const import (
    CONF_ENABLE_SMART_HOME_ZONE,
    CONF_SMART_HOME_ZONE_DEVICE_IDS,
)

_ID_KEYS = (
    "equipmentId", "physicalUnitId", "unitId", "controllerId", "heatPumpId",
    "parentDeviceId", "equipmentSerialNumber", "unitSerialNumber",
)
_ID_VALUE = re.compile(r"[A-Za-z0-9_.:\-]{1,128}")
_ZONE_KEYS = (
    "zoneId", "name", "commandOnly", "supportedModes", "mode", "temperature",
    "setpoint", "setpointHeat", "setpointCool", "setpointRangeMin",
    "setpointRangeMax", "isCelsius", "indoorHumidity", "indoorCo2",
    "humidificationSetpoint", "dehumidificationSetpoint", "fanMode",
    "supportedFanModes", "damperPosition", "hvacAction",
)
_KNOWN_MODES = {"off", "auto", "heat", "cool", "heatcool", "heat_cool"}


def _candidate_ids(raw: object) -> dict[str, str]:
    if not isinstance(raw, Mapping):
        return {}
    return {
        key: str(value)
        for key in _ID_KEYS
        if isinstance(value := raw.get(key), (str, int))
        and not isinstance(value, bool)
        and _ID_VALUE.fullmatch(str(value))
    }


def _zone_summary(zone) -> dict:
    raw = zone.raw_data
    modes = raw.get("supportedModes")
    if isinstance(modes, str):
        modes = modes.split(",")
    if not isinstance(modes, (list, tuple)):
        modes = []
    # Field presence documents the payload, even when a value is null.
    # No current temperature, humidity, setpoints, raw payload, or OAuth data is returned.
    return {
        "zone_id": raw.get("zoneId")
        if isinstance(raw.get("zoneId"), (int, str))
        and str(raw.get("zoneId")).isdigit() else None,
        "name": raw["name"][:120] if isinstance(raw.get("name"), str) else None,
        "command_only": raw.get("commandOnly")
        if isinstance(raw.get("commandOnly"), bool) else None,
        "declared_modes": [
            value.strip().lower()
            for value in modes
            if isinstance(value, str) and value.strip().lower() in _KNOWN_MODES
        ],
        "present_fields": [key for key in _ZONE_KEYS if key in raw],
        "non_null_fields": [key for key in _ZONE_KEYS if raw.get(key) is not None],
        "equipment_identity_candidates": _candidate_ids(raw),
    }


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: ConfigEntry
) -> dict:
    """Return allowlisted discovery metadata from the coordinator's memory."""
    coordinator = getattr(entry, "runtime_data", None)
    systems = getattr(coordinator, "data", None)
    refresh_ok = bool(getattr(coordinator, "last_update_success", False))
    enabled = entry.options.get(CONF_ENABLE_SMART_HOME_ZONE, True)
    selection_configured = CONF_SMART_HOME_ZONE_DEVICE_IDS in entry.options
    selected = entry.options.get(CONF_SMART_HOME_ZONE_DEVICE_IDS)
    selected = selected if isinstance(selected, list) else []
    devices = []
    for system in systems or ():
        for device in system.devices:
            eligible = enabled and selection_configured and device.id in selected
            fresh = bool(getattr(device, "zones_fresh", False))
            has_zone_snapshot = fresh or bool(device.zones)
            zones = (
                [_zone_summary(zone) for zone in device.zones]
                if eligible and has_zone_snapshot else None
            )
            devices.append({
                "api_device_id": device.id,
                "cloud_system_id": system.id,
                "zone_query_enabled": eligible,
                "zone_data_fresh": eligible and fresh and refresh_ok,
                "firmware_metadata_fresh": bool(getattr(device, "firmware_fresh", False)) and refresh_ok,
                "subscription_metadata_fresh": bool(getattr(system, "subscription_fresh", False)) and refresh_ok,
                "zone_count": len(zones) if zones is not None else None,
                "zones": zones,
                "equipment_identity_candidates": {
                    "system": _candidate_ids(system.raw_data),
                    "device": _candidate_ids(device.raw_data),
                    "product": _candidate_ids(device.raw_data.get("product")),
                },
            })
    return {
        "schema_version": 1,
        "report_generated_at_utc": dt_util.utcnow().isoformat(),
        "source": "existing_myUplink_coordinator_snapshot",
        "has_snapshot": systems is not None,
        "last_refresh_succeeded": refresh_ok,
        "inventory_may_be_stale": systems is not None and not refresh_ok,
        "zone_selection_configured": selection_configured,
        "selected_zone_device_count": len(selected),
        "devices": devices,
    }
