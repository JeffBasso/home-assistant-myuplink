"""Config flow for myUplink."""

from __future__ import annotations

from collections.abc import Mapping
import json
import logging
from typing import Any

import jwt
import voluptuous as vol
from voluptuous.schema_builder import Schema

from homeassistant.config_entries import (
    SOURCE_REAUTH,
    SOURCE_RECONFIGURE,
    ConfigEntry,
    OptionsFlowWithReload,
)
from homeassistant.const import CONF_SCAN_INTERVAL, UnitOfTime
from homeassistant.core import callback
from homeassistant.data_entry_flow import FlowResult
from homeassistant.helpers import config_entry_oauth2_flow, selector
from homeassistant.helpers.typing import ConfigType

from .const import (
    CONF_ADDITIONAL_PARAMETER,
    CONF_DISCONNECTED_AVAILABLE,
    CONF_EQUIPMENT_GROUPS,
    CONF_ENABLE_SMART_HOME_MODE,
    CONF_ENABLE_SMART_HOME_ZONE,
    CONF_SMART_HOME_ZONE_DEVICE_IDS,
    CONF_EXPERT_MODE,
    CONF_FETCH_FIRMWARE,
    CONF_FIRMWARE_CACHE_HOURS,
    DEFAULT_FIRMWARE_CACHE_HOURS,
    CONF_FETCH_NOTIFICATIONS,
    CONF_PARAMETER_WHITELIST,
    CONF_PLATFORM_OVERRIDE,
    CONF_WRITABLE_OVERRIDE,
    CONF_WRITABLE_WITHOUT_SUBSCRIPTION,
    DEFAULT_PLATFORM_OVERRIDE,
    DEFAULT_SCAN_INTERVAL,
    DEFAULT_WRITABLE_OVERRIDE,
    DOMAIN,
    MAX_SCAN_INTERVAL,
    MIN_SCAN_INTERVAL,
    SCAN_INTERVAL_STEP,
    SCOPES,
)

_LOGGER = logging.getLogger(__name__)


def get_smart_home_zone_device_options(config_entry: ConfigEntry) -> list[dict[str, str]]:
    """Build selector options from coordinator data and retain selected missing IDs."""
    discovered: dict[str, str] = {}
    coordinator = getattr(config_entry, "runtime_data", None)
    for system in getattr(coordinator, "data", ()) or ():
        for device in getattr(system, "devices", ()) or ():
            discovered[device.id] = device.name

    selected = config_entry.options.get(CONF_SMART_HOME_ZONE_DEVICE_IDS, ())
    if isinstance(selected, (list, tuple)):
        for device_id in selected:
            discovered.setdefault(
                str(device_id), f"{device_id} (temporarily unavailable)"
            )
    for group in config_entry.options.get(CONF_EQUIPMENT_GROUPS, ()):
        if isinstance(group, dict):
            for device_id in group.get("device_ids", ()):
                discovered.setdefault(
                    str(device_id), f"{device_id} (temporarily unavailable)"
                )

    return [
        {"value": device_id, "label": name}
        for device_id, name in sorted(discovered.items(), key=lambda item: item[1].casefold())
    ]


def get_zone_selection_status(data: Mapping[str, Any]) -> str:
    """Explain whether the entry has completed the device-selection migration."""
    if CONF_SMART_HOME_ZONE_DEVICE_IDS not in data:
        return "Not configured (migration required)"
    selected = data[CONF_SMART_HOME_ZONE_DEVICE_IDS]
    count = len(selected) if isinstance(selected, (list, tuple)) else 0
    return f"Configured ({count} selected)"


def get_options_schema(
    data: ConfigType,
    device_options: list[dict[str, str]] | None = None,
    include_equipment_setup: bool = False,
) -> Schema:
    """Return the options schema."""
    selected = data.get(CONF_SMART_HOME_ZONE_DEVICE_IDS, [])
    if not isinstance(selected, (list, tuple)):
        selected = []
    schema = {
        vol.Required(
            CONF_ENABLE_SMART_HOME_MODE,
            default=data.get(CONF_ENABLE_SMART_HOME_MODE, True),
        ): selector.BooleanSelector(),
        vol.Required(
            CONF_ENABLE_SMART_HOME_ZONE,
            default=data.get(CONF_ENABLE_SMART_HOME_ZONE, True),
        ): selector.BooleanSelector(),
        vol.Optional(
            CONF_SMART_HOME_ZONE_DEVICE_IDS,
            default=list(selected),
        ): selector.SelectSelector(
            selector.SelectSelectorConfig(options=device_options or [], multiple=True)
        ),
        vol.Required(CONF_FETCH_FIRMWARE, default=data.get(CONF_FETCH_FIRMWARE, True)):
            selector.BooleanSelector(),
        vol.Required(
            CONF_FETCH_NOTIFICATIONS,
            default=data.get(CONF_FETCH_NOTIFICATIONS, True),
        ): selector.BooleanSelector(),
        vol.Required(
            CONF_SCAN_INTERVAL,
            default=data.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL),
        ): selector.NumberSelector(
            selector.NumberSelectorConfig(
                min=MIN_SCAN_INTERVAL,
                max=MAX_SCAN_INTERVAL,
                mode=selector.NumberSelectorMode.BOX,
                step=SCAN_INTERVAL_STEP,
                unit_of_measurement=UnitOfTime.SECONDS,
            )
        ),
        vol.Required(
            CONF_DISCONNECTED_AVAILABLE,
            default=data.get(CONF_DISCONNECTED_AVAILABLE, False),
        ): selector.BooleanSelector(),
        vol.Required(CONF_EXPERT_MODE, default=data.get(CONF_EXPERT_MODE, False)):
            selector.BooleanSelector(),
    }
    if include_equipment_setup:
        schema[vol.Optional("configure_equipment_groups", default=False)] = (
            selector.BooleanSelector()
        )
    return vol.Schema(schema)


def get_expert_schema(data: ConfigType) -> Schema:
    """Return the expert schema."""
    try:
        platform_override = json.dumps(
            json.loads(
                data.get(CONF_PLATFORM_OVERRIDE, json.dumps(DEFAULT_PLATFORM_OVERRIDE))
            )
        )
    except json.decoder.JSONDecodeError:
        platform_override = json.dumps(DEFAULT_PLATFORM_OVERRIDE)

    try:
        writable_override = json.dumps(
            json.loads(
                data.get(CONF_WRITABLE_OVERRIDE, json.dumps(DEFAULT_WRITABLE_OVERRIDE))
            )
        )
    except json.decoder.JSONDecodeError:
        writable_override = json.dumps(DEFAULT_WRITABLE_OVERRIDE)

    try:
        parameter_whitlist = json.dumps(
            json.loads(data.get(CONF_PARAMETER_WHITELIST, "[]"))
        )
    except json.decoder.JSONDecodeError:
        parameter_whitlist = "[]"

    try:
        additional_parameter = json.dumps(
            json.loads(data.get(CONF_ADDITIONAL_PARAMETER, "[]"))
        )
    except json.decoder.JSONDecodeError:
        additional_parameter = "[]"

    return vol.Schema(
        {
            vol.Optional(
                CONF_FIRMWARE_CACHE_HOURS,
                default=data.get(CONF_FIRMWARE_CACHE_HOURS, DEFAULT_FIRMWARE_CACHE_HOURS),
            ): vol.All(vol.Coerce(int), vol.Range(min=1, max=168)),
            vol.Optional(
                CONF_PLATFORM_OVERRIDE,
                default=platform_override,
            ): selector.TextSelector(selector.TextSelectorConfig(multiline=True)),
            vol.Optional(
                CONF_WRITABLE_WITHOUT_SUBSCRIPTION,
                default=data.get(CONF_WRITABLE_WITHOUT_SUBSCRIPTION, True),
            ): selector.BooleanSelector(),
            vol.Optional(
                CONF_WRITABLE_OVERRIDE,
                default=writable_override,
            ): selector.TextSelector(selector.TextSelectorConfig(multiline=True)),
            vol.Optional(
                CONF_PARAMETER_WHITELIST,
                default=parameter_whitlist,
            ): selector.TextSelector(selector.TextSelectorConfig(multiline=True)),
            vol.Optional(
                CONF_ADDITIONAL_PARAMETER,
                default=additional_parameter,
            ): selector.TextSelector(selector.TextSelectorConfig(multiline=True)),
        }
    )


class OAuth2FlowHandler(
    config_entry_oauth2_flow.AbstractOAuth2FlowHandler, domain=DOMAIN
):
    """Config flow to handle myUplink OAuth2 authentication."""

    DOMAIN = DOMAIN

    VERSION = 1
    MINOR_VERSION = 2

    _data: dict[str, Any] = {}

    _options: dict[str, Any] = {}

    @property
    def logger(self) -> logging.Logger:
        """Return logger."""
        return logging.getLogger(__name__)

    @property
    def extra_authorize_data(self) -> dict:
        """Extra data that needs to be appended to the authorize url."""
        return {"scope": " ".join(SCOPES)}

    async def async_step_reauth(self, entry_data: Mapping[str, Any]) -> FlowResult:
        """Perform reauth upon an API authentication error."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: Mapping[str, Any] | None = None
    ) -> FlowResult:
        """Dialog that informs the user that reauth is required."""
        if user_input is None:
            return self.async_show_form(step_id="reauth_confirm")
        return await self.async_step_user()

    async def async_step_reconfigure(
        self, user_input: Mapping[str, Any] | None = None
    ) -> FlowResult:
        """User initiated reconfiguration."""
        return await self.async_step_user()

    async def async_oauth_create_entry(self, data: dict) -> FlowResult:
        """Create an entry for the flow."""
        _LOGGER.debug("Finishing post-oauth configuration")

        token = jwt.decode(
            data["token"]["access_token"], options={"verify_signature": False}
        )

        await self.async_set_unique_id(token["sub"])
        if self.source == SOURCE_REAUTH:
            self._abort_if_unique_id_mismatch()
            return self.async_update_reload_and_abort(
                self._get_reauth_entry(), data_updates=data
            )
        if self.source == SOURCE_RECONFIGURE:
            self._abort_if_unique_id_mismatch()
            return self.async_update_reload_and_abort(
                self._get_reconfigure_entry(), data_updates=data
            )
        self._abort_if_unique_id_configured()

        self._data = data
        return await self.async_step_options()

    async def async_step_options(
        self, options_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Handle the options step."""
        if options_input is None:
            return self.async_show_form(
                step_id="options", data_schema=get_options_schema(self._options)
            )
        self._options = options_input
        if options_input.get(CONF_EXPERT_MODE, False):
            return await self.async_step_expert()
        return self.async_create_entry(
            title=self.flow_impl.name, data=self._data, options=self._options
        )

    async def async_step_expert(
        self, expert_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Handle the expert step."""
        if expert_input is None:
            return self.async_show_form(
                step_id="expert", data_schema=get_expert_schema(self._options)
            )
        self._options.update(expert_input)
        return self.async_create_entry(
            title=self.flow_impl.name, data=self._data, options=self._options
        )

    @staticmethod
    @callback
    def async_get_options_flow(
        config_entry: ConfigEntry,
    ) -> OptionsFlow:
        """Return the myUplink options flow."""
        return OptionsFlow()


class OptionsFlow(OptionsFlowWithReload):
    """Options flow to handle myUplink options."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Initialize form."""
        self.options = dict(self.config_entry.options)
        return await self.async_step_options(options_input=user_input)

    async def async_step_options(
        self, options_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Handle the options step."""
        if options_input is None:
            return self.async_show_form(
                step_id="options",
                data_schema=get_options_schema(
                    self.options,
                    get_smart_home_zone_device_options(self.config_entry),
                    include_equipment_setup=True,
                ),
                description_placeholders={
                    "zone_selection_status": get_zone_selection_status(self.options)
                },
            )
        self._configure_equipment_groups = bool(
            options_input.pop("configure_equipment_groups", False)
        )
        self.options.update(options_input)
        if options_input.get(CONF_EXPERT_MODE, False):
            return await self.async_step_expert()
        if self._configure_equipment_groups:
            return await self.async_step_equipment_group_menu()
        return self.async_create_entry(title="", data=self.options)

    async def async_step_equipment_group_menu(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Offer repeatable equipment group configuration."""
        return self.async_show_menu(
            step_id="equipment_group_menu",
            menu_options=[
                "equipment_group_add",
                "equipment_group_remove",
                "equipment_group_done",
            ],
        )

    async def async_step_equipment_group_add(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Add or edit an explicitly confirmed equipment group."""
        errors: dict[str, str] = {}
        groups = self.options.get(CONF_EQUIPMENT_GROUPS, [])
        existing = next(
            (
                item for item in groups
                if isinstance(item, dict)
                and item.get("id") == (user_input or {}).get("id")
            ),
            {},
        )
        if user_input is not None:
            equipment_id = str(user_input.get("id", "")).strip()
            if not equipment_id or not all(
                char.isalnum() or char == "_" for char in equipment_id
            ):
                errors["id"] = "invalid_id"
            elif not str(user_input.get("name", "")).strip():
                errors["name"] = "required"
            elif not user_input.get("device_ids"):
                errors["device_ids"] = "required"
            else:
                self._pending_equipment_group = {
                    "id": equipment_id,
                    "name": str(user_input["name"]).strip(),
                    "equipment_type": str(
                        user_input.get("equipment_type", "geothermal_hvac")
                    ),
                    "device_ids": list(dict.fromkeys(user_input["device_ids"])),
                }
                return await self.async_step_equipment_group_bindings()

        device_options = get_smart_home_zone_device_options(self.config_entry)
        return self.async_show_form(
            step_id="equipment_group_add",
            data_schema=vol.Schema(
                {
                    vol.Required("id", default=existing.get("id", "")):
                        selector.TextSelector(),
                    vol.Required("name", default=existing.get("name", "")):
                        selector.TextSelector(),
                    vol.Required(
                        "equipment_type",
                        default=existing.get("equipment_type", "geothermal_hvac"),
                    ): selector.SelectSelector(
                        selector.SelectSelectorConfig(
                            options=[
                                {"value": "geothermal_hvac", "label": "Geothermal HVAC"},
                                {"value": "hvac", "label": "HVAC equipment"},
                                {"value": "water_heater", "label": "Domestic hot water"},
                            ]
                        )
                    ),
                    vol.Required(
                        "device_ids",
                        default=list(existing.get("device_ids", ())),
                    ): selector.SelectSelector(
                        selector.SelectSelectorConfig(
                            options=device_options,
                            multiple=True,
                        )
                    ),
                }
            ),
            errors=errors,
        )

    async def async_step_equipment_group_bindings(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Confirm cached zone identities against existing HA climate entities."""
        group = getattr(self, "_pending_equipment_group", None)
        if not group:
            return await self.async_step_equipment_group_menu()
        coordinator = getattr(self.config_entry, "runtime_data", None)
        selected = set(group["device_ids"])
        discovered: list[tuple[str, str]] = []
        for system in getattr(coordinator, "data", ()) or ():
            for device in getattr(system, "devices", ()) or ():
                if device.id not in selected:
                    continue
                for zone in getattr(device, "zones", ()) or ():
                    field = f"{device.name} / {zone.name} ({zone.id})"
                    discovered.append((field, f"{device.id}:{zone.id}"))

        old_groups = self.options.get(CONF_EQUIPMENT_GROUPS, [])
        old = next(
            (
                item for item in old_groups
                if isinstance(item, dict) and item.get("id") == group["id"]
            ),
            {},
        )
        old_bindings = old.get("zone_bindings", {})
        if not discovered:
            group["zone_bindings"] = {
                zone_key: entity_id
                for zone_key, entity_id in old_bindings.items()
                if str(zone_key).split(":", 1)[0] in selected
            }
            groups = [
                item for item in old_groups
                if not isinstance(item, dict) or item.get("id") != group["id"]
            ]
            groups.append(group)
            self.options[CONF_EQUIPMENT_GROUPS] = groups
            return await self.async_step_equipment_group_menu()
        if user_input is not None:
            current_keys = {zone_key for _, zone_key in discovered}
            bindings = {
                zone_key: user_input[field]
                for field, zone_key in discovered
                if user_input.get(field)
            }
            for zone_key, entity_id in old_bindings.items():
                device_id = str(zone_key).split(":", 1)[0]
                if device_id in selected and zone_key not in current_keys:
                    bindings[zone_key] = entity_id
            group["zone_bindings"] = bindings
            groups = [
                item for item in old_groups
                if not isinstance(item, dict) or item.get("id") != group["id"]
            ]
            groups.append(group)
            self.options[CONF_EQUIPMENT_GROUPS] = groups
            return await self.async_step_equipment_group_menu()

        schema: dict[Any, Any] = {}
        for field, zone_key in discovered:
            schema[vol.Optional(field, default=old_bindings.get(zone_key, ""))] = (
                selector.EntitySelector(selector.EntitySelectorConfig(domain="climate"))
            )
        return self.async_show_form(
            step_id="equipment_group_bindings",
            data_schema=vol.Schema(schema),
            description_placeholders={
                "equipment_name": group["name"],
                "message": (
                    "Choose an existing climate entity for each discovered zone. "
                    "Leave a field empty when no verified entity association exists. "
                    "Choices use cached coordinator data; no cloud request is made."
                ),
            },
        )

    async def async_step_equipment_group_remove(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Remove a local group definition only."""
        groups = self.options.get(CONF_EQUIPMENT_GROUPS, [])
        options = [
            {"value": group.get("id"), "label": group.get("name", group.get("id"))}
            for group in groups if isinstance(group, dict)
        ]
        if not options:
            return await self.async_step_equipment_group_menu()
        if user_input is not None:
            remove_id = user_input.get("equipment_id")
            self.options[CONF_EQUIPMENT_GROUPS] = [
                group for group in groups
                if not isinstance(group, dict) or group.get("id") != remove_id
            ]
            return await self.async_step_equipment_group_menu()
        return self.async_show_form(
            step_id="equipment_group_remove",
            data_schema=vol.Schema(
                {
                    vol.Required("equipment_id"): selector.SelectSelector(
                        selector.SelectSelectorConfig(options=options)
                    )
                }
            ),
        )

    async def async_step_equipment_group_done(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Save the equipment membership definitions."""
        return self.async_create_entry(title="", data=self.options)

    async def async_step_expert(
        self, expert_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Handle the expert step."""
        if expert_input is None:
            return self.async_show_form(
                step_id="expert", data_schema=get_expert_schema(self.options)
            )
        self.options.update(expert_input)
        if getattr(self, "_configure_equipment_groups", False):
            return await self.async_step_equipment_group_menu()
        return self.async_create_entry(title="", data=self.options)
