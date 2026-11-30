"""Isolated Home Assistant Core acceptance with simulated myUplink equipment."""

import asyncio
from datetime import UTC, datetime, timedelta
import json
import os
from pathlib import Path
from functools import partial
from unittest.mock import AsyncMock, patch

from homeassistant.components.recorder import get_instance
from homeassistant.components.recorder.history import state_changes_during_period
from homeassistant.config_entries import ConfigEntryState
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.helpers.recorder import async_initialize_recorder
from homeassistant.setup import async_setup_component
import pytest
from pytest_homeassistant.common import MockConfigEntry

from custom_components.myuplink.api import Device, MyUplink, System, Zone
from custom_components.myuplink.const import CONF_EQUIPMENT_GROUPS, DOMAIN, SCOPES


@pytest.fixture
def hass_config_dir(hass_tmp_config_dir):
    """Make the checked-out custom integration visible to the isolated loader."""
    target = Path(hass_tmp_config_dir) / "custom_components"
    target.symlink_to(Path(__file__).resolve().parents[2] / "custom_components")
    return hass_tmp_config_dir


@pytest.mark.parametrize("environment", ["headless", "recorder", "browser"])
async def test_entry_modes_and_equipment_options(hass, hass_client, hass_access_token, hass_ws_client, environment):
    """Load the real integration, call climate service and complete a zone binding."""
    if environment == "browser" and not os.environ.get("PLAYWRIGHT_MODULE"):
        pytest.skip("Authenticated test requires the CI Chromium harness")
    with_frontend = environment != "headless"
    started_at = datetime.now(UTC) - timedelta(seconds=1)
    if environment == "recorder":
        async_initialize_recorder(hass)
        assert await async_setup_component(hass, "recorder", {"recorder": {"commit_interval": 0}})
    if with_frontend:
        assert await async_setup_component(hass, "frontend", {})
        from homeassistant.components.onboarding import DOMAIN as ONBOARDING_DOMAIN

        hass.data.pop(ONBOARDING_DOMAIN, None)
    entry = MockConfigEntry(
        domain=DOMAIN,
        version=1,
        minor_version=2,
        data={"token": {"scope": " ".join(SCOPES)}},
        options={
            "scan_interval": 600,
            "fetch_firmware": False,
            "fetch_notifications": False,
            "enable_smart_home_mode": False,
            "smart_home_zone_device_ids": ["synthetic-device"],
            CONF_EQUIPMENT_GROUPS: [{
                "id": "synthetic_equipment", "name": "Synthetic Equipment",
                "equipment_type": "geothermal_hvac", "device_ids": ["synthetic-device"],
            }],
        },
    )
    entry.add_to_hass(hass)
    prior_options = dict(entry.options)
    advertise_modes = True

    async def get_systems(api, _deadline=None):
        system = System({"systemId": "synthetic-system", "name": "Test"}, api)
        device = Device({
            "id": "synthetic-device",
            "product": {"name": "Synthetic Thermostat", "serialNumber": "synthetic-serial"},
            "connectionState": "Connected",
            "currentFwVersion": "test",
        }, system)
        device.parameters_fresh = True
        device.zones_fresh = True
        device.zones = [
            Zone({
                "zoneId": 1,
                "name": "North",
                "commandOnly": False,
                "mode": "heat",
                "supportedModes": "off, heat, cool" if advertise_modes else None,
                "temperature": 21,
                "setpointHeat": 22,
                "setpointCool": 24,
                "setpointRangeMin": 10,
                "setpointRangeMax": 30,
            }, device)
        ]
        system.devices = [device]
        return [system]

    with (
        patch("custom_components.myuplink.config_entry_oauth2_flow.async_get_config_entry_implementation", new_callable=AsyncMock),
        patch("custom_components.myuplink.AsyncConfigEntryAuth.async_get_access_token", new_callable=AsyncMock),
        patch("custom_components.myuplink.AsyncConfigEntryAuth.request", new_callable=AsyncMock, side_effect=AssertionError("Unexpected myUplink network request")),
        patch.object(MyUplink, "get_systems", get_systems),
        patch.object(MyUplink, "patch_zone_property", new_callable=AsyncMock, return_value=True) as write,
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        assert entry.state is ConfigEntryState.LOADED
        assert bool(hass.data.get("myuplink_climatemaster_card_registered")) is with_frontend
        if with_frontend:
            client = await hass_client(hass)
            asset = await client.get("/myuplink/climatemaster-hvac-card-1.8.6-beta.5.js")
            assert asset.status == 200
            assert "climatemaster-hvac-card" in await asset.text()
        registry = er.async_get(hass)
        native_climate = registry.async_get_entity_id(
            "climate", DOMAIN, "myuplink_synthetic-device_1_thermostat"
        )
        assert native_climate is not None
        assert hass.states.get(native_climate).state == "heat"
        await hass.services.async_call(
            "climate", "set_temperature", {"entity_id": native_climate, "temperature": 23}, blocking=True,
        )
        write.assert_awaited_once_with("synthetic-device", "1", "setpointHeat", 23)
        write.reset_mock()
        await hass.services.async_call(
            "climate", "set_hvac_mode",
            {"entity_id": native_climate, "hvac_mode": "cool"}, blocking=True,
        )
        write.assert_awaited_once_with("synthetic-device", "1", "mode", "cool")
        assert hass.states.get(native_climate).state == "heat"
        coordinator = entry.runtime_data
        fresh = await get_systems(coordinator.data[0].api)
        fresh[0].devices[0].zones[0].raw_data["mode"] = "cool"
        coordinator.async_set_updated_data(fresh)
        assert hass.states.get(native_climate).state == "cool"
        assert hass.states.get(native_climate).attributes["equipment_mode_request"]["status"] == "confirmed"
        model_id = registry.async_get_entity_id(
            "sensor", DOMAIN, "myuplink_equipment_synthetic_equipment_model"
        )
        assert hass.states.get(model_id).attributes["zone_entities"] == [native_climate]
        devices = dr.async_get(hass)
        equipment_device = devices.async_get(registry.async_get(model_id).device_id)
        thermostat_device = devices.async_get(registry.async_get(native_climate).device_id)
        assert equipment_device is not None and thermostat_device is not None

        if environment == "browser":
            write.reset_mock()
            await capture_authenticated_dashboard(
                hass, hass_client, hass_access_token, hass_ws_client, model_id
            )
            write.assert_awaited_once_with("synthetic-device", "1", "mode", "heat")

        hass.states.async_set("climate.reference_thermostat", "heat")
        flow = hass.config_entries.options
        result = await flow.async_init(entry.entry_id)
        flow_id = result["flow_id"]
        initial = entry.options | {"configure_equipment_groups": True}
        initial = {key: value for key, value in initial.items() if key in result["data_schema"].schema}
        result = await flow.async_configure(flow_id, initial)
        assert result["step_id"] == "equipment_group_menu"
        result = await flow.async_configure(flow_id, {"next_step_id": "equipment_group_add"})
        assert result["step_id"] == "equipment_group_add"
        result = await flow.async_configure(flow_id, {
            "id": "synthetic_equipment",
            "name": "Synthetic Equipment",
            "equipment_type": "geothermal_hvac",
            "device_ids": ["synthetic-device"],
        })
        assert result["step_id"] == "equipment_group_bindings"
        field = str(next(iter(result["data_schema"].schema)))
        result = await flow.async_configure(flow_id, {field: "climate.reference_thermostat"})
        assert result["step_id"] == "equipment_group_menu"
        advertise_modes = False
        result = await flow.async_configure(flow_id, {"next_step_id": "equipment_group_done"})
        assert result["type"] is FlowResultType.CREATE_ENTRY
        await hass.async_block_till_done()
        assert entry.options[CONF_EQUIPMENT_GROUPS][0]["zone_bindings"] == {
            "synthetic-device:1": "climate.reference_thermostat",
        }
        model_id = registry.async_get_entity_id(
            "sensor", DOMAIN, "myuplink_equipment_synthetic_equipment_model"
        )
        assert model_id is not None
        assert hass.states.get(model_id).state == "online"
        inventory = hass.states.get(model_id).attributes["capability_inventory"]
        assert inventory["known_zone_modes"]["synthetic-device:1"] == ("cool", "heat", "off")
        assert not hass.states.get(model_id).attributes["zones"][0]["mode_capabilities"]["writable"]
        native_after_mapping = hass.states.get(native_climate)
        assert native_after_mapping is None or native_after_mapping.state == "unavailable"
        assert hass.states.get("climate.reference_thermostat").state == "heat"

        advertise_modes = True
        hass.config_entries.async_update_entry(entry, options=prior_options)
        assert await hass.config_entries.async_reload(entry.entry_id)
        await hass.async_block_till_done()
        assert hass.states.get(native_climate).state == "heat"
        assert hass.states.get("climate.reference_thermostat").state == "heat"
        assert devices.async_get(registry.async_get(model_id).device_id).id == equipment_device.id
        thermostat_after = devices.async_get(registry.async_get(native_climate).device_id)
        assert thermostat_after.id == thermostat_device.id
        assert thermostat_after.via_device_id == equipment_device.id
        if environment == "recorder":
            await get_instance(hass).async_block_till_done()
            history = await hass.async_add_executor_job(partial(
                state_changes_during_period, hass, started_at, entity_id=native_climate
            ))
            states = [state.state for state in history[native_climate]]
            assert "cool" in states and states[-1] == "heat"
        assert await hass.config_entries.async_unload(entry.entry_id)
        inactive_model = hass.states.get(model_id)
        assert inactive_model is None or inactive_model.state == "unavailable"
        assert registry.async_get_entity_id(
            "sensor", DOMAIN, "myuplink_equipment_synthetic_equipment_model"
        ) == model_id
        assert registry.async_get_entity_id(
            "climate", DOMAIN, "myuplink_synthetic-device_1_thermostat"
        ) == native_climate

async def test_native_dashboard_placement_preserves_existing_views(hass, hass_ws_client):
    """Use Home Assistant's storage-mode editor API against isolated data."""
    assert await async_setup_component(hass, "frontend", {})
    client = await hass_ws_client(hass)
    message_id = 0

    async def request(command, **data):
        nonlocal message_id
        message_id += 1
        await client.send_json({"id": message_id, "type": command, **data})
        response = await client.receive_json()
        assert response["id"] == message_id
        assert response["success"], response
        return response.get("result")

    cards = [
        {"type": "custom:climatemaster-hvac-card", "equipment_entity": "sensor.synthetic"},
        {"type": "custom:climatemaster-dhw-card", "entities": ["water_heater.synthetic"]},
        {"type": "custom:climatemaster-diagnostics-card", "equipment_entity": "sensor.synthetic"},
    ]
    existing = {"views": [{"title": "Home", "cards": [{"type": "markdown", "content": "Keep"}]}]}
    await request("lovelace/config/save", config=existing)
    original = await request("lovelace/config")
    assert original == existing
    placed = {"views": [*original["views"], {"title": "HVAC", "cards": cards[:1]}]}
    await request("lovelace/config/save", config=placed)
    assert await request("lovelace/config", force=True) == placed

    await request(
        "lovelace/dashboards/create", title="Synthetic ClimateMaster",
        url_path="synthetic-climatemaster", show_in_sidebar=True, require_admin=False,
    )
    dedicated = {"views": [{"title": "ClimateMaster", "cards": cards}]}
    await request("lovelace/config/save", url_path="synthetic-climatemaster", config=dedicated)
    assert await request("lovelace/config", url_path="synthetic-climatemaster", force=True) == dedicated
    assert await request("lovelace/config", force=True) == placed

async def capture_authenticated_dashboard(hass, hass_client, token, hass_ws_client, model_id):
    """Load real Lovelace with a disposable owner token and synthetic equipment."""
    hass.states.async_set("water_heater.synthetic", "eco", {
        "friendly_name": "Simulated water heater",
        "current_temperature": 48, "target_temperature": 51,
        "temperature_unit": "°C", "current_operation": "eco",
    })
    model = hass.states.get(model_id)
    model_attrs = dict(model.attributes)
    native_id = model_attrs["zone_entities"][0]
    native_state = hass.states.get(native_id)
    native_attrs = dict(native_state.attributes)
    native_attrs.update({
        "friendly_name": "Cooling Zone",
        "current_temperature": 70.2, "current_humidity": 42,
        "temperature": 71, "temperature_unit": "°F",
        "hvac_action": "cooling", "supported_features": 13,
        "target_temp_step": 0.5, "min_temp": 50, "max_temp": 90,
        "hvac_modes": ["off", "heat", "cool"],
        "fan_modes": ["auto", "low", "high"], "fan_mode": "auto",
        "humidity": 45, "min_humidity": 30, "max_humidity": 65,
        "target_humidity_step": 5,
    })
    hass.states.async_set(native_id, "cool", native_attrs)
    demo_zones = [{
        **model_attrs["zones"][0], "name": "Cooling Zone", "mode": "cool",
        "available": True, "temperature": 70.2, "humidity": 42,
        "setpoint": 71, "climate_entity_id": native_id,
    }]
    demo_entities = [
        ("climate.synthetic_standby", "cool", "Standby Zone", 69.8, 44, 70, "idle"),
        ("climate.synthetic_idle", "heat", "Idle Zone", 71.1, 41, 71, "idle"),
        ("climate.synthetic_off", "off", "Off Zone", 68.4, 43, 68, "off"),
        ("climate.synthetic_unavailable", "unavailable", "Unavailable Zone", None, None, None, ""),
    ]
    for entity_id, mode, name, temperature, humidity, target, action in demo_entities:
        attrs = {
            "friendly_name": name, "hvac_modes": ["off", "heat", "cool"],
            "supported_features": 1, "temperature_unit": "°F",
            "target_temp_step": 0.5, "min_temp": 50, "max_temp": 90,
            "hvac_action": action,
        }
        if temperature is not None:
            attrs.update({"current_temperature": temperature, "current_humidity": humidity, "temperature": target})
        hass.states.async_set(entity_id, mode, attrs)
        demo_zones.append({
            "key": f"synthetic-preview:{entity_id}", "zone_id": entity_id,
            "device_id": "synthetic-preview", "name": name, "climate_entity_id": entity_id,
            "available": mode != "unavailable", "mode": mode, "temperature": temperature,
            "humidity": humidity, "setpoint": target, "heating_setpoint": target,
            "cooling_setpoint": target, "temperature_unit": "°F",
        })
    model_attrs["equipment_name"] = "Synthetic Equipment"
    model_attrs["zones"] = demo_zones
    measurements = dict(model_attrs.get("measurements", {}))
    measurements.update({
        "960130": {"value": "Cool", "unit": "", "native": True, "fresh": True},
        "960422": {"value": 42, "unit": "%", "native": True, "fresh": True},
        "960433": {"value": 800, "unit": "rpm", "native": True, "fresh": True},
    })
    model_attrs["measurements"] = measurements
    hass.states.async_set(model_id, "online", model_attrs)
    hass.states.async_set("climate.synthetic_offline", "unavailable")
    client = await hass_ws_client(hass)
    await client.send_json({
        "id": 1, "type": "lovelace/dashboards/create", "title": "ClimateMaster staging",
        "url_path": "climatemaster-staging", "show_in_sidebar": True, "require_admin": False,
    })
    assert (await client.receive_json())["success"]
    await client.send_json({
        "id": 2, "type": "lovelace/config/save", "url_path": "climatemaster-staging",
        "config": {"views": [
            {"title": "HVAC", "path": "hvac", "type": "panel", "cards": [
                {"type": "custom:climatemaster-hvac-card", "equipment_entity": model_id},
            ]},
            {"title": "Diagnostics", "path": "diagnostics", "type": "panel", "cards": [
                {"type": "custom:climatemaster-diagnostics-card", "equipment_entity": model_id},
            ]},
            {"title": "Domestic Hot Water", "path": "dhw", "type": "panel", "cards": [
                {"type": "custom:climatemaster-dhw-card", "entities": ["water_heater.synthetic"]},
            ]},
            {"title": "Card picker test", "path": "picker", "type": "masonry", "cards": []},
        ]},
    })
    assert (await client.receive_json())["success"]
    http = await hass_client(hass)
    process = await asyncio.create_subprocess_exec(
        "node", "tests/frontend/check_authenticated_staging.mjs",
        stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    payload = json.dumps({"origin": str(http.make_url("/")).rstrip("/"), "token": token}).encode()
    try:
        out, err = await asyncio.wait_for(process.communicate(payload), timeout=120)
    finally:
        if process.returncode is None:
            process.kill()
            await process.wait()
    assert process.returncode == 0, (out + err).decode()
