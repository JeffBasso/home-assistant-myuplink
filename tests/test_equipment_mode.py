"""Simulated native writes through the Home Assistant climate entity entry point."""

import asyncio
from types import SimpleNamespace
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock

from homeassistant.components.climate import HVACMode
from homeassistant.exceptions import HomeAssistantError

from custom_components.myuplink.api import Zone
from custom_components.myuplink.climate import MyUplinkZoneClimateEntity
from custom_components.myuplink.equipment_mode import EquipmentModeCoordinator


class EquipmentModeTests(IsolatedAsyncioTestCase):
    def setUp(self):
        self.patch = AsyncMock(return_value=True)
        self.coordinator = SimpleNamespace(
            data=self.snapshot(), last_update_success=True,
            async_update_listeners=lambda: self.commands.async_observe_snapshot()
        )
        self.groups = [
            {"id": "down", "name": "Downstairs", "device_ids": ["down"]},
            {"id": "up", "name": "Upstairs", "device_ids": ["up"]},
        ]
        self.commands = EquipmentModeCoordinator(self.coordinator, self.groups)
        self.commands._remove_listener = lambda: None
        self.addCleanup(self.commands.async_close)

    def snapshot(self, down_modes=("heat", "heat", "off")):
        system = SimpleNamespace(api=SimpleNamespace(patch_zone_property=self.patch))
        system.devices = []
        for name, modes in (("down", down_modes), ("up", ("heat",))):
            device = SimpleNamespace(
                id=name, system=system, connection_state="Connected",
                parameters=[], parameters_fresh=True, zones_fresh=True,
                firmware_fresh=False,
            )
            device.zones = [
                Zone({
                    "zoneId": index, "name": f"Zone {index}", "commandOnly": False,
                    "mode": mode, "supportedModes": "off, heat, cool",
                    "setpointHeat": 19 + index, "setpointCool": 23 + index,
                }, device)
                for index, mode in enumerate(modes, 1)
            ]
            system.devices.append(device)
        return [system]

    async def test_any_native_thermostat_dispatches_only_to_active_equipment_members(self):
        device = self.coordinator.data[0].devices[0]
        entity = object.__new__(MyUplinkZoneClimateEntity)
        entity._equipment_modes = self.commands
        entity._device = device
        entity._zone = device.zones[1]
        await entity.async_set_hvac_mode(HVACMode.COOL)
        await entity.async_set_hvac_mode(HVACMode.COOL)
        self.assertEqual(
            [call.args for call in self.patch.await_args_list],
            [("down", "2", "mode", "cool"), ("down", "1", "mode", "cool")],
        )
        self.assertEqual([zone.mode for zone in device.zones], ["heat", "heat", "off"])
        self.assertEqual([zone.setpoint_heating for zone in device.zones], [20, 21, 22])
        with self.assertRaisesRegex(HomeAssistantError, "fresh equipment"):
            await entity.async_set_hvac_mode(HVACMode.HEAT)

        self.coordinator.data = self.snapshot(("cool", "cool", "off"))
        await entity.async_set_hvac_mode(HVACMode.COOL)
        self.assertEqual(self.patch.await_count, 2)

    async def test_other_equipment_can_dispatch_while_first_waits_for_confirmation(self):
        await self.commands.async_set_mode("down", 1, "cool")
        await self.commands.async_set_mode("up", 1, "cool")
        self.assertEqual(self.patch.await_args.args, ("up", "1", "mode", "cool"))

    async def test_partial_failure_reports_uncertainty_and_waits_for_fresh_data(self):
        self.patch.side_effect = [True, False]
        with self.assertRaisesRegex(HomeAssistantError, "failed or uncertain"):
            await self.commands.async_set_mode("down", 1, "cool")
        with self.assertRaisesRegex(HomeAssistantError, "fresh equipment"):
            await self.commands.async_set_mode("down", 1, "cool")
        self.coordinator.data = self.snapshot(("cool", "heat", "off"))
        self.coordinator.async_update_listeners()
        self.assertEqual(self.commands.status_for_device("down")["status"], "partial_or_conflicting")
        self.assertEqual(self.patch.await_count, 2)

    async def test_group_preflight_protects_unavailable_and_externally_bound_zones(self):
        self.coordinator.data[0].devices[0].zones_fresh = False
        with self.assertRaisesRegex(HomeAssistantError, "unavailable"):
            await self.commands.async_set_mode("down", 1, "cool")
        self.coordinator.data = self.snapshot()
        self.groups[0]["zone_bindings"] = {"down:2": "climate.synthetic"}
        with self.assertRaisesRegex(HomeAssistantError, "write ownership"):
            await self.commands.async_set_mode("down", 1, "cool")
        self.patch.assert_not_awaited()

    async def test_off_only_affects_initiator_and_unassigned_zone_uses_legacy_path(self):
        await self.commands.async_set_mode("down", 1, "off")
        self.patch.assert_awaited_once_with("down", "1", "mode", "off")
        self.assertFalse(await self.commands.async_set_mode("standalone", 1, "heat"))

    async def test_concurrent_duplicates_wait_for_serial_dispatch(self):
        started = asyncio.Event()
        release = asyncio.Event()

        async def acknowledge(*args):
            started.set()
            await release.wait()
            return True

        self.patch.side_effect = acknowledge
        first = asyncio.create_task(self.commands.async_set_mode("down", 1, "cool"))
        await asyncio.wait_for(started.wait(), timeout=1)
        second = asyncio.create_task(self.commands.async_set_mode("down", 2, "cool"))
        await asyncio.sleep(0)
        self.assertFalse(second.done())
        self.assertEqual(self.patch.await_count, 1)
        release.set()
        self.assertEqual(await asyncio.gather(first, second), [True, True])
        self.assertEqual(self.patch.await_count, 2)

    async def test_snapshot_change_mid_dispatch_prevents_remaining_writes(self):
        async def acknowledge(*args):
            self.coordinator.data = self.snapshot()
            return True

        self.patch.side_effect = acknowledge
        with self.assertRaisesRegex(HomeAssistantError, "changed during mode dispatch"):
            await self.commands.async_set_mode("down", 1, "cool")
        self.patch.assert_awaited_once()

    async def test_external_mode_changes_do_not_write_and_ack_is_automatic(self):
        self.coordinator.data = self.snapshot(("cool", "heat", "off"))
        self.coordinator.async_update_listeners()
        self.patch.assert_not_awaited()
        await self.commands.async_set_mode("down", 1, "cool")
        self.assertEqual(self.commands.status_for_device("down")["status"], "awaiting_telemetry")
        self.coordinator.data = self.snapshot(("cool", "cool", "off"))
        self.coordinator.async_update_listeners()
        self.assertEqual(self.commands.status_for_device("down")["status"], "confirmed")
        self.patch.assert_awaited_once()

    async def test_expiration_requires_new_telemetry_before_retry(self):
        await self.commands.async_set_mode("down", 1, "cool")
        pending = self.commands._pending["down"]
        self.commands._expire("down", pending)
        self.assertEqual(self.commands.status_for_device("down")["status"], "expired")
        with self.assertRaisesRegex(HomeAssistantError, "after expiration"):
            await self.commands.async_set_mode("down", 1, "cool")
        self.coordinator.data = self.snapshot()
        await self.commands.async_set_mode("down", 1, "cool")
        self.assertEqual(self.patch.await_count, 4)

    async def test_fresh_zone_data_is_independent_of_parameter_availability(self):
        self.coordinator.data[0].devices[0].parameters_fresh = False
        await self.commands.async_set_mode("down", 1, "cool")
        self.assertEqual(self.patch.await_count, 2)
