"""Offline regression coverage for the Phase 4 myUplink candidate.

All identifiers are synthetic and all HTTP responses are mocked. No cloud API
or physical equipment is contacted by this suite.
"""

import asyncio
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, patch

from aiohttp import ClientResponseError
from homeassistant.helpers.update_coordinator import UpdateFailed

from custom_components.myuplink.api import (
    AsyncConfigEntryAuth,
    Device,
    MyUplink,
    System,
)
from custom_components.myuplink.config_flow import (
    get_options_schema,
    get_smart_home_zone_device_options,
    get_zone_selection_status,
)
from custom_components.myuplink.const import (
    CONF_ENABLE_SMART_HOME_MODE,
    CONF_ENABLE_SMART_HOME_ZONE,
    CONF_FETCH_FIRMWARE,
    CONF_FETCH_NOTIFICATIONS,
    CONF_SMART_HOME_ZONE_DEVICE_IDS,
)
from custom_components.myuplink.entity import MyUplinkParameterEntity
from custom_components.myuplink.equipment_model import (
    build_equipment_models,
    get_equipment_parent_id,
    get_zone_climate_bindings,
)
from custom_components.myuplink.diagnostics import async_get_config_entry_diagnostics
from custom_components.myuplink import _create_update_method, _raise_api_update_error


class FakeResponse:
    def __init__(self, body=None, status=200, headers=None):
        self.body = body if body is not None else {}
        self.status = status
        self.headers = headers or {}
        self.released = False

    def raise_for_status(self):
        if self.status >= 400:
            raise ClientResponseError(
                request_info=None,
                history=(),
                status=self.status,
                message=f"HTTP {self.status}",
            )

    async def json(self):
        return self.body

    def release(self):
        self.released = True


@asynccontextmanager
async def request_slot():
    yield


def api_error(status):
    return ClientResponseError(
        request_info=None, history=(), status=status, message=f"HTTP {status}"
    )


class SelectionAndRefreshTests(IsolatedAsyncioTestCase):
    def setUp(self):
        self.device_ids = [f"synthetic-device-{i:02d}" for i in range(10)]
        self.zone_device_ids = self.device_ids[:5]
        self.raw_systems = [
            {
                "systemId": f"synthetic-system-{i:02d}",
                "name": f"System {i}",
                "devices": [
                    {
                        "id": device_id,
                        "product": {"name": f"Thermostat {i}"},
                        "serialNumber": f"synthetic-serial-{i:02d}",
                        "connectionState": "Connected",
                        "currentFwVersion": "1.24",
                    }
                ],
            }
            for i, device_id in enumerate(self.device_ids)
        ]
        self.auth = SimpleNamespace(
            rate_limit_limit=25,
            rate_limit_remaining=None,
            rate_limit_reset_at=None,
        )
        options = {
            CONF_ENABLE_SMART_HOME_MODE: True,
            CONF_ENABLE_SMART_HOME_ZONE: True,
            CONF_SMART_HOME_ZONE_DEVICE_IDS: self.zone_device_ids.copy(),
            CONF_FETCH_FIRMWARE: True,
            CONF_FETCH_NOTIFICATIONS: False,
            "enable_smart_home_zone": True,
            "enable_smart_home_mode": True,
        }
        self.entry = SimpleNamespace(options=options)
        self.client = MyUplink(self.auth, "en-US", self.entry)
        self.paths = []
        self.fail_zone = None
        self.fail_points = {}
        self.fail_firmware = {}
        self.fail_subscriptions = {}
        self.fail_notifications = {}

        async def request(method, path, **kwargs):
            self.paths.append((method.upper(), path))
            if path.startswith("systems/me?"):
                return FakeResponse({"systems": self.raw_systems})
            if path.endswith("/subscriptions"):
                system_id = path.split("/")[1]
                if system_id in self.fail_subscriptions:
                    return FakeResponse(status=self.fail_subscriptions[system_id])
                return FakeResponse(
                    {
                        "subscriptions": [
                            {
                                "type": "manage",
                                "validUntil": (
                                    datetime.now(timezone.utc) + timedelta(days=1)
                                ).isoformat(),
                            }
                        ]
                    }
                )
            if path.endswith("/smart-home-mode"):
                return FakeResponse({"smartHomeMode": "Normal"})
            if "/notifications/active?" in path:
                system_id = path.split("/")[1]
                if system_id in self.fail_notifications:
                    return FakeResponse(status=self.fail_notifications[system_id])
                return FakeResponse({"notifications": []})
            if path.endswith("/points"):
                device_id = path.split("/")[1]
                if device_id in self.fail_points:
                    return FakeResponse(status=self.fail_points[device_id])
                return FakeResponse([])
            if path.endswith("/firmware-info"):
                device_id = path.split("/")[1]
                if device_id in self.fail_firmware:
                    return FakeResponse(status=self.fail_firmware[device_id])
                return FakeResponse(
                    {
                        "deviceId": device_id,
                        "firmwareId": 1,
                        "currentFwVersion": "1.24",
                        "desiredFwVersion": "1.24",
                    }
                )
            if path.endswith("/smart-home-zones"):
                device_id = path.split("/")[1]
                if device_id == self.fail_zone:
                    raise TimeoutError("synthetic zone timeout")
                return FakeResponse(
                    [
                        {
                            "zoneId": 1,
                            "name": "Synthetic Zone",
                            "mode": "heat",
                            "commandOnly": False,
                        }
                    ]
                )
            raise AssertionError(f"Unexpected endpoint: {path}")

        self.client._request = AsyncMock(side_effect=request)

    def calls(self, suffix):
        return [path for _, path in self.paths if path.endswith(suffix)]

    async def test_multi_system_ten_devices_cold_warm_and_firmware_revision(self):
        systems = await self.client.get_systems()
        self.assertEqual(sum(len(system.devices) for system in systems), 10)
        self.assertEqual(len({system.id for system in systems}), 10)
        self.assertEqual(len(self.paths), 46)
        self.assertEqual(len(self.calls("/smart-home-zones")), 5)

        self.paths.clear()
        await self.client.get_systems()
        self.assertEqual(len(self.paths), 26)
        self.assertEqual(self.calls("/firmware-info"), [])
        self.assertEqual(self.calls("/subscriptions"), [])

        self.raw_systems[0]["devices"][0]["currentFwVersion"] = "1.25"
        self.paths.clear()
        await self.client.get_systems()
        self.assertEqual(
            self.calls("/firmware-info"),
            [f"devices/{self.device_ids[0]}/firmware-info"],
        )

    async def test_missing_selection_is_unconfigured_and_sends_no_zone_request(self):
        self.entry.options.pop(CONF_SMART_HOME_ZONE_DEVICE_IDS)
        self.assertFalse(CONF_SMART_HOME_ZONE_DEVICE_IDS in self.entry.options)
        await self.client.get_systems()
        self.assertEqual(self.calls("/smart-home-zones"), [])

    async def test_explicit_empty_selection_sends_no_zone_request(self):
        self.entry.options[CONF_SMART_HOME_ZONE_DEVICE_IDS] = []
        await self.client.get_systems()
        self.assertEqual(self.calls("/smart-home-zones"), [])

    async def test_global_disable_suppresses_zone_requests_and_preserves_selection(self):
        self.entry.options[CONF_ENABLE_SMART_HOME_ZONE] = False
        selected = self.entry.options[CONF_SMART_HOME_ZONE_DEVICE_IDS].copy()
        await self.client.get_systems()
        self.assertEqual(self.calls("/smart-home-zones"), [])
        self.assertEqual(self.entry.options[CONF_SMART_HOME_ZONE_DEVICE_IDS], selected)

    async def test_only_selected_devices_receive_zone_requests(self):
        await self.client.get_systems()
        self.assertEqual(
            set(self.calls("/smart-home-zones")),
            {f"devices/{device_id}/smart-home-zones" for device_id in self.zone_device_ids},
        )

    async def test_selector_uses_cached_devices_and_retains_missing_selection(self):
        system = System(self.raw_systems[0], self.client)
        system.devices = [
            Device(self.raw_systems[0]["devices"][0], system)
        ]
        self.entry.runtime_data = SimpleNamespace(data=[system])
        stale_id = "synthetic-previously-selected-device"
        self.entry.options[CONF_SMART_HOME_ZONE_DEVICE_IDS] = [stale_id]
        before = self.client._request.await_count
        choices = get_smart_home_zone_device_options(self.entry)
        self.assertEqual(self.client._request.await_count, before)
        by_id = {choice["value"]: choice["label"] for choice in choices}
        self.assertIn(self.device_ids[0], by_id)
        self.assertIn("temporarily unavailable", by_id[stale_id])
        self.assertEqual(
            get_zone_selection_status({CONF_SMART_HOME_ZONE_DEVICE_IDS: []}),
            "Configured (0 selected)",
        )
        self.assertEqual(
            get_zone_selection_status({}),
            "Not configured (migration required)",
        )

    def test_options_schema_contains_multi_select(self):
        choices = [{"value": "synthetic-device-1", "label": "Example iGate"}]
        schema = get_options_schema(
            {CONF_SMART_HOME_ZONE_DEVICE_IDS: ["synthetic-device-1"]}, choices
        )
        field = next(
            key
            for key in schema.schema
            if getattr(key, "schema", None) == CONF_SMART_HOME_ZONE_DEVICE_IDS
        )
        select_config = schema.schema[field].config
        self.assertEqual(select_config["options"], choices)
        self.assertTrue(select_config["multiple"])

    async def test_diagnostics_report_uses_only_selected_cached_zones(self):
        systems = await self.client.get_systems()
        self.entry.runtime_data = SimpleNamespace(
            data=systems, last_update_success=True
        )
        before = self.client._request.await_count
        report = await async_get_config_entry_diagnostics(None, self.entry)
        self.assertEqual(self.client._request.await_count, before)
        self.assertTrue(report["zone_selection_configured"])
        self.assertEqual(report["selected_zone_device_count"], 5)
        self.assertEqual(
            sum(device["zone_count"] == 1 for device in report["devices"]),
            5,
        )

    async def test_zone_timeout_keeps_points_but_marks_zone_stale(self):
        await self.client.get_systems()
        self.fail_zone = self.device_ids[0]
        self.paths.clear()
        result = await self.client.get_systems()
        self.assertEqual(len(result), 10)
        self.assertFalse(result[0].devices[0].zones_fresh)
        self.assertEqual(result[0].devices[0].zones[0].id, 1)
        self.assertTrue(result[0].devices[0].parameters_fresh)
        self.assertTrue(result[1].devices[0].zones_fresh)

    async def test_firmware_cache_expiration_and_revision_invalidation(self):
        await self.client.get_systems()
        cached = self.client._firmware_cache[self.device_ids[0]]
        self.client._firmware_cache[self.device_ids[0]] = (
            cached[0],
            0.0,
            cached[2],
            cached[3],
        )
        self.paths.clear()
        await self.client.get_systems()
        self.assertIn(
            f"devices/{self.device_ids[0]}/firmware-info",
            self.calls("/firmware-info"),
        )

    async def test_subscription_cache_expiration_triggers_refresh(self):
        await self.client.get_systems()
        self.paths.clear()
        self.client._subscriptions["synthetic-system-00"] = (
            __import__("time").monotonic() - 21601,
            datetime.now(timezone.utc) + timedelta(days=1),
        )
        await self.client.get_systems()
        self.assertEqual(len(self.calls("/subscriptions")), 1)

    async def test_optional_firmware_and_subscription_failures_keep_points(self):
        self.fail_firmware[self.device_ids[0]] = 503
        self.fail_subscriptions["synthetic-system-00"] = 403
        systems = await self.client.get_systems()
        self.assertEqual(len(systems), 10)
        self.assertTrue(all(device.parameters_fresh for s in systems for device in s.devices))
        self.assertNotIn("synthetic-system-00", self.client._subscriptions)

    async def test_optional_notification_failure_does_not_discard_points(self):
        self.entry.options[CONF_FETCH_NOTIFICATIONS] = True
        self.fail_notifications["synthetic-system-00"] = 429
        systems = await self.client.get_systems()
        self.assertEqual(len(systems), 10)
        self.assertFalse(systems[0].notifications_fresh)
        self.assertTrue(systems[0].devices[0].parameters_fresh)
        self.assertTrue(systems[1].notifications_fresh)

    async def test_partial_device_telemetry_isolated_and_unavailable(self):
        self.fail_points[self.device_ids[0]] = 503
        systems = await self.client.get_systems()
        devices = [device for system in systems for device in system.devices]
        self.assertFalse(devices[0].parameters_fresh)
        self.assertEqual(devices[0].parameters, [])
        self.assertTrue(all(device.parameters_fresh for device in devices[1:]))

    async def test_all_device_telemetry_failure_fails_refresh(self):
        self.fail_points.update({device_id: 503 for device_id in self.device_ids})
        with self.assertRaises(UpdateFailed):
            await self.client.get_systems()

    async def test_parameter_entities_cannot_present_failed_device_data_as_live(self):
        device = SimpleNamespace(
            parameters_fresh=False,
            connection_state="Connected",
            system=SimpleNamespace(api=SimpleNamespace(entry=SimpleNamespace(options={}))),
        )
        entity = object.__new__(MyUplinkParameterEntity)
        entity.coordinator = SimpleNamespace(last_update_success=True)
        entity._parameter_fresh = True
        entity._device = device
        self.assertFalse(entity.available)


class AuthorizationTests(IsolatedAsyncioTestCase):
    def setUp(self):
        self.auth = SimpleNamespace(
            rate_limit_limit=25,
            rate_limit_remaining=None,
            rate_limit_reset_at=None,
        )
        self.entry = SimpleNamespace(
            options={
                CONF_ENABLE_SMART_HOME_ZONE: True,
                CONF_SMART_HOME_ZONE_DEVICE_IDS: ["synthetic-device"],
                "writable_without_subscription": False,
            }
        )
        self.client = MyUplink(self.auth, "en-US", self.entry)
        self.system = System(
            {
                "systemId": "synthetic-system",
                "name": "Synthetic System",
                "devices": [
                    {
                        "id": "synthetic-device",
                        "product": {"name": "Thermostat"},
                        "serialNumber": "synthetic-serial",
                        "connectionState": "Connected",
                        "currentFwVersion": "1.24",
                    }
                ],
            },
            self.client,
        )
        self.device = Device(self.system.raw_data["devices"][0], self.system)
        self.system.devices = [self.device]
        self.client.systems = [self.system]
        self.dispatched = []
        self.expire_before_preflight = False

        async def request(method, path, **kwargs):
            if kwargs.get("preflight"):
                if self.expire_before_preflight:
                    self.client._subscriptions["synthetic-system"] = (
                        0.0,
                        datetime.now(timezone.utc) - timedelta(seconds=1),
                    )
                kwargs["preflight"]()
            self.dispatched.append((method.upper(), path))
            status = getattr(self, "write_status", 200) if method.upper() == "PATCH" else 200
            return FakeResponse({}, status=status)

        self.client._request = AsyncMock(side_effect=request)
        self.client._subscriptions["synthetic-system"] = (
            __import__("time").monotonic(),
            datetime.now(timezone.utc) + timedelta(hours=1),
        )
        self.system.premium_manage = True
        self.system.subscription_fresh = True

    async def test_parameter_write_rechecks_authorization_at_dispatch(self):
        self.expire_before_preflight = True
        with self.assertRaises(PermissionError):
            await self.client.patch_parameter("synthetic-device", "160121", 71)
        self.assertFalse(any(path.endswith("/points") for _, path in self.dispatched))

    async def test_zone_write_rechecks_authorization_at_dispatch(self):
        self.expire_before_preflight = True
        with self.assertRaises(PermissionError):
            await self.client.patch_zone_property(
                "synthetic-device", "1", "setpointHeat", "71"
            )
        self.assertFalse(any("/zones/" in path for _, path in self.dispatched))

    async def test_fresh_authorization_permits_parameter_and_zone_writes(self):
        self.assertTrue(
            await self.client.patch_parameter("synthetic-device", "160121", 71)
        )
        self.assertTrue(
            await self.client.patch_zone_property(
                "synthetic-device", "1", "setpointHeat", "71"
            )
        )
        self.assertEqual(
            [method for method, _ in self.dispatched],
            ["PATCH", "PATCH"],
        )

    async def test_revoked_subscription_blocks_zone_write_before_dispatch(self):
        async def revoked(method, path, **kwargs):
            if path.endswith("/subscriptions"):
                return FakeResponse(status=403)
            self.dispatched.append((method.upper(), path))
            return FakeResponse({})

        self.client._request = AsyncMock(side_effect=revoked)
        self.client._subscriptions["synthetic-system"] = (
            -1000.0,
            datetime.now(timezone.utc) + timedelta(hours=1),
        )
        with self.assertRaises(ClientResponseError):
            await self.client.patch_zone_property(
                "synthetic-device", "1", "setpointHeat", "71"
            )
        self.assertEqual(self.dispatched, [])
        self.assertEqual(
            self.client._request.await_args_list[0].args[1],
            "systems/synthetic-system/subscriptions",
        )
        self.assertNotIn("synthetic-system", self.client._subscriptions)

    async def test_revoked_subscription_invalidates_401_and_403_cache(self):
        for status in (401, 403):
            self.client._subscriptions["synthetic-system"] = (
                __import__("time").monotonic(),
                datetime.now(timezone.utc) + timedelta(hours=1),
            )
            response = FakeResponse(status=status)
            self.client._request = AsyncMock(return_value=response)
            with self.assertRaises(ClientResponseError):
                await self.client._fetch_subscription_metadata("synthetic-system")
            self.assertNotIn("synthetic-system", self.client._subscriptions)

    async def test_optional_403_refresh_clears_derived_authorization_state(self):
        self.client._subscriptions["synthetic-system"] = (
            __import__("time").monotonic(),
            datetime.now(timezone.utc) + timedelta(hours=1),
        )
        self.system.subscription_fresh = False
        async def denied(method, path, **kwargs):
            return FakeResponse(status=403)
        self.client._request = AsyncMock(side_effect=denied)
        await self.client._update_subscription_metadata(self.system)
        self.assertFalse(self.system.premium_manage)
        self.assertFalse(self.system.subscription_fresh)

    async def test_write_response_401_or_403_invalidates_cached_grant(self):
        for status in (401, 403):
            self.client._subscriptions["synthetic-system"] = (
                __import__("time").monotonic(),
                datetime.now(timezone.utc) + timedelta(hours=1),
            )
            self.client._request = AsyncMock(return_value=FakeResponse(status=status))
            with self.assertRaises(ClientResponseError):
                await self.client.patch_zone_property(
                    "synthetic-device", "1", "mode", "heat"
                )
            self.assertNotIn("synthetic-system", self.client._subscriptions)

    async def test_401_subscription_failure_invalidates_and_propagates(self):
        self.client._subscriptions["synthetic-system"] = (
            __import__("time").monotonic(),
            datetime.now(timezone.utc) + timedelta(hours=1),
        )
        self.system.premium_manage = True
        self.system.subscription_fresh = False
        self.client._request = AsyncMock(return_value=FakeResponse(status=401))
        with self.assertRaises(ClientResponseError):
            await self.client._update_subscription_metadata(self.system)
        self.assertNotIn("synthetic-system", self.client._subscriptions)
        self.assertFalse(self.system.premium_manage)
        self.assertFalse(self.system.subscription_fresh)

    async def test_parameter_write_stops_after_revoked_subscription_lookup(self):
        async def revoked(method, path, **kwargs):
            return FakeResponse(status=403)
        self.client._subscriptions["synthetic-system"] = (
            -1000.0,
            datetime.now(timezone.utc) + timedelta(hours=1),
        )
        self.client._request = AsyncMock(side_effect=revoked)
        with self.assertRaises(ClientResponseError):
            await self.client.patch_parameter("synthetic-device", "160121", 71)
        self.assertEqual(self.client._request.await_count, 1)
        self.assertEqual(
            self.client._request.await_args.args[1],
            "systems/synthetic-system/subscriptions",
        )
        self.assertNotIn("synthetic-system", self.client._subscriptions)

    async def test_writable_without_subscription_bypass_is_preserved(self):
        self.client.writable_without_subscription = True
        self.client._subscriptions.clear()
        await self.client.patch_zone_property("synthetic-device", "1", "mode", "heat")
        self.assertEqual(len(self.dispatched), 1)
        self.assertEqual(self.client._request.await_count, 1)


class AuthenticatedRequestTests(IsolatedAsyncioTestCase):
    async def make_auth(self, responses):
        session = SimpleNamespace(request=AsyncMock(side_effect=responses))
        oauth = SimpleNamespace(async_ensure_token_valid=AsyncMock())
        auth = AsyncConfigEntryAuth(session, oauth)
        auth.async_get_access_token = AsyncMock(return_value="synthetic-token")
        return auth, session

    async def test_get_429_honors_retry_after_and_reset_then_retries(self):
        auth, session = await self.make_auth(
            [
                FakeResponse(
                    status=429,
                    headers={
                        "RateLimit-Limit": "25",
                        "RateLimit-Remaining": "0",
                        "RateLimit-Reset": "3",
                        "Retry-After": "5",
                    },
                ),
                FakeResponse({"ok": True}),
            ]
        )
        with patch(
            "custom_components.myuplink.api.asyncio.sleep", new_callable=AsyncMock
        ) as sleep:
            response = await auth.request(
                "GET", "devices/synthetic-device/points", request_slot=request_slot
            )
        self.assertEqual(response.status, 200)
        self.assertEqual(session.request.await_count, 2)
        self.assertAlmostEqual(sleep.await_args.args[0], 5.1, delta=0.2)

    async def test_429_equipment_write_is_never_retried(self):
        auth, session = await self.make_auth([FakeResponse(status=429)])
        with patch(
            "custom_components.myuplink.api.asyncio.sleep", new_callable=AsyncMock
        ) as sleep:
            response = await auth.request(
                "PATCH",
                "devices/synthetic-device/points",
                request_slot=request_slot,
            )
        self.assertEqual(response.status, 429)
        self.assertEqual(session.request.await_count, 1)
        sleep.assert_not_awaited()

    async def test_persistent_429_is_mapped_to_coordinator_rate_limit_failure(self):
        auth, session = await self.make_auth([FakeResponse(status=429) for _ in range(3)])
        with patch(
            "custom_components.myuplink.api.asyncio.sleep", new_callable=AsyncMock
        ):
            response = await auth.request(
                "GET", "systems/me", request_slot=request_slot
            )
        self.assertEqual(session.request.await_count, 3)
        with self.assertRaises(UpdateFailed) as ctx:
            _raise_api_update_error(api_error(response.status))
        self.assertIn("429", str(ctx.exception))

    async def test_401_and_403_are_classified_as_auth_failures(self):
        from homeassistant.exceptions import ConfigEntryAuthFailed
        for status in (401, 403):
            with self.assertRaises(ConfigEntryAuthFailed):
                _raise_api_update_error(api_error(status))

    async def test_interactive_request_uses_reserved_quota_and_wait_releases_lock(self):
        self.auth = SimpleNamespace(
            rate_limit_limit=25,
            rate_limit_remaining=3,
            rate_limit_reset_at=datetime.now() + timedelta(seconds=30),
        )
        client = MyUplink(
            self.auth,
            "en-US",
            SimpleNamespace(options={CONF_SMART_HOME_ZONE_DEVICE_IDS: []}),
        )
        optional_entered = asyncio.Event()

        async def optional():
            async with client._request_slot(optional=True, interactive=False):
                optional_entered.set()

        task = asyncio.create_task(optional())
        await asyncio.sleep(0)
        await asyncio.sleep(0)
        self.assertFalse(client.lock.locked())
        async with asyncio.timeout(1):
            async with client._request_slot(optional=False, interactive=True):
                self.assertTrue(client.lock.locked())
        task.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await task
        self.assertFalse(client.lock.locked())
        self.assertEqual(client._interactive_waiters, 0)
        self.assertFalse(optional_entered.is_set())

    async def test_concurrent_interactive_and_refresh_slots_release_lock(self):
        client = MyUplink(
            SimpleNamespace(rate_limit_limit=None, rate_limit_remaining=None, rate_limit_reset_at=None),
            "en-US",
            SimpleNamespace(options={CONF_SMART_HOME_ZONE_DEVICE_IDS: []}),
        )

        async def run(interactive):
            async with client._request_slot(optional=False, interactive=interactive):
                await asyncio.sleep(0)

        await asyncio.wait_for(
            asyncio.gather(
                run(True),
                run(False),
                run(True),
                run(False),
            ),
            timeout=1,
        )
        self.assertFalse(client.lock.locked())
        self.assertEqual(client._interactive_waiters, 0)


class UnloadTests(IsolatedAsyncioTestCase):
    async def test_coordinator_refresh_callback_propagates_cancellation(self):
        started = asyncio.Event()
        async def blocked_refresh(deadline):
            started.set()
            await asyncio.Event().wait()
        callback = _create_update_method(
            SimpleNamespace(get_systems=blocked_refresh)
        )
        task = asyncio.create_task(callback())
        await asyncio.wait_for(started.wait(), timeout=1)
        task.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await task

    async def test_unload_delegates_to_home_assistant_platform_lifecycle(self):
        from unittest.mock import patch

        from custom_components.myuplink import PLATFORMS, async_unload_entry

        hass = SimpleNamespace(
            config_entries=SimpleNamespace(
                async_unload_platforms=AsyncMock(return_value=True)
            )
        )
        entry = SimpleNamespace()
        with patch(
            "custom_components.myuplink.async_unload_services", new=AsyncMock()
        ) as unload_services:
            self.assertTrue(await async_unload_entry(hass, entry))
        hass.config_entries.async_unload_platforms.assert_awaited_once_with(
            entry, PLATFORMS
        )
        unload_services.assert_awaited_once_with(hass)


if __name__ == "__main__":
    import unittest

    unittest.main()


class EquipmentModelTests(IsolatedAsyncioTestCase):
    """Synthetic model tests use cached objects only and never issue API calls."""

    @staticmethod
    def _device(device_id, zones, parameter_ids=()):
        parameters = [
            SimpleNamespace(
                id=parameter_id,
                value=42 if parameter_id == 960422 else 1,
                string_value="Heat" if parameter_id == 960130 else "",
                unit="%" if parameter_id == 960422 else "",
                timestamp="2026-11-29T00:00:00Z",
            )
            for parameter_id in parameter_ids
        ]
        zone_objects = [
            SimpleNamespace(
                id=index,
                name=f"Zone {index}",
                supported_modes="heat,cool",
                mode="heat",
                temperature=68.0 + index,
                indoor_humidity=40.0 + index,
                setpoint=70.0 + index,
                setpoint_heating=70.0 + index,
                setpoint_cooling=75.0 + index,
                is_celsius=False,
            )
            for index in zones
        ]
        return SimpleNamespace(
            id=device_id,
            name=f"Synthetic {device_id}",
            connection_state="Connected",
            parameters=parameters,
            parameters_fresh=True,
            zones=zone_objects,
            zones_fresh=True,
            firmware_fresh=True,
            firmware_info=SimpleNamespace(current_version="synthetic-fw-1"),
        )

    @staticmethod
    def _system(*devices):
        return SimpleNamespace(devices=list(devices))

    def test_explicit_membership_and_five_cached_zones_are_stable(self):
        device = self._device("synthetic-device-a", range(1, 6), (960130, 960422))
        definition = {
            "id": "downstairs-test",
            "name": "Downstairs Test",
            "equipment_type": "geothermal_hvac",
            "device_ids": ["synthetic-device-a"],
            "zone_bindings": {
                f"synthetic-device-a:{index}": f"climate.synthetic_zone_{index}"
                for index in range(1, 6)
            },
        }
        first = build_equipment_models([self._system(device)], [definition])
        second = build_equipment_models([self._system(device)], [definition])
        model = first[0]
        self.assertEqual(first, second)
        self.assertEqual(model.device_ids, ("synthetic-device-a",))
        self.assertEqual(len(model.zones), 5)
        self.assertEqual(model.availability, "online")
        self.assertIn("unit_capacity", model.capabilities)
        self.assertEqual(model.zones[0].temperature, 69.0)
        self.assertEqual(model.zones[0].climate_entity_id, "climate.synthetic_zone_1")
        self.assertEqual(
            get_zone_climate_bindings([definition])["synthetic-device-a:1"],
            "climate.synthetic_zone_1",
        )

    def test_unavailable_or_missing_device_is_retained_without_reassociation(self):
        device = self._device("synthetic-device-a", (1,))
        device.connection_state = "Disconnected"
        device.parameters_fresh = False
        definition = {
            "id": "equipment-a",
            "name": "Unit A",
            "device_ids": ["synthetic-device-a", "synthetic-device-missing"],
        }
        model = build_equipment_models([self._system(device)], [definition])[0]
        self.assertEqual(model.device_ids, ("synthetic-device-a", "synthetic-device-missing"))
        self.assertEqual(model.missing_device_ids, ("synthetic-device-missing",))
        self.assertEqual(model.unavailable_device_ids, model.device_ids)
        self.assertEqual(model.availability, "unavailable")
        self.assertEqual(len(model.zones), 1)

    def test_duplicate_native_point_source_is_not_guessed(self):
        left = self._device("synthetic-left", (), (960422,))
        right = self._device("synthetic-right", (), (960422,))
        definition = {
            "id": "equipment-a",
            "name": "Unit A",
            "device_ids": ["synthetic-left", "synthetic-right"],
        }
        model = build_equipment_models([self._system(left, right)], [definition])[0]
        self.assertNotIn(960422, model.parameter_sources)
        self.assertNotIn("unit_capacity", model.capabilities)

    def test_explicit_parameter_source_override_resolves_duplicate_point(self):
        left = self._device("synthetic-left", (), (960422,))
        right = self._device("synthetic-right", (), (960422,))
        definition = {
            "id": "equipment-a",
            "name": "Unit A",
            "device_ids": ["synthetic-left", "synthetic-right"],
            "parameter_sources": {"960422": "synthetic-right"},
        }
        model = build_equipment_models([self._system(left, right)], [definition])[0]
        self.assertEqual(model.parameter_sources[960422][0].id, "synthetic-right")
        self.assertIn("unit_capacity", model.capabilities)


class EquipmentParentRelationshipTests(IsolatedAsyncioTestCase):
    def test_only_uniquely_confirmed_device_membership_creates_parent_link(self):
        definitions = [
            {"id": "unit-down", "device_ids": ["synthetic-device-a"]},
            {"id": "unit-up", "device_ids": ["synthetic-device-b"]},
        ]
        self.assertEqual(get_equipment_parent_id("synthetic-device-a", definitions), "unit-down")
        self.assertIsNone(get_equipment_parent_id("synthetic-unknown", definitions))

    def test_conflicting_equipment_membership_fails_closed(self):
        definitions = [
            {"id": "unit-down", "device_ids": ["synthetic-device-a"]},
            {"id": "unit-up", "device_ids": ["synthetic-device-a"]},
        ]
        self.assertIsNone(get_equipment_parent_id("synthetic-device-a", definitions))
