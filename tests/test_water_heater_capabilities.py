"""Validate existing native DHW mappings independently from ClimateMaster cards."""

from types import SimpleNamespace
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, PropertyMock, patch

from homeassistant.components.water_heater import WaterHeaterEntityFeature
from homeassistant.exceptions import HomeAssistantError

from custom_components.myuplink.water_heater import MyUplinkWaterHeaterEntity


def point(parameter_id, value, **metadata):
    return SimpleNamespace(
        id=parameter_id, value=value, update_parameter=AsyncMock(), **metadata
    )


class NativeWaterHeaterTests(IsolatedAsyncioTestCase):
    def setUp(self):
        self.entity = object.__new__(MyUplinkWaterHeaterEntity)
        self.entity._device = SimpleNamespace(parameters=[])

    async def test_sparse_native_points_remain_read_only(self):
        self.entity._device.parameters = [point(528, 47)]
        self.entity._update_from_parameters()
        self.assertEqual(self.entity.current_temperature, 47)
        self.assertIsNone(self.entity.target_temperature)
        self.assertEqual(self.entity.supported_features, 0)
        with self.assertRaises(HomeAssistantError):
            with patch.object(MyUplinkWaterHeaterEntity, "available", new_callable=PropertyMock, return_value=True):
                await self.entity.async_set_temperature(49)

    async def test_native_ranges_operations_and_write_ownership(self):
        target = point(527, 48, min_value=3000, max_value=6000, scale_value=.01, is_writable=True)
        operation = point(500, 0, enum_values=[{"text": "Eco", "value": "1"}], is_writable=True)
        self.entity._device.parameters = [target, operation, point(406, 1, string_value="Eco")]
        self.entity._update_from_parameters()
        self.assertEqual(self.entity.current_operation, "Eco")
        self.assertEqual(self.entity.operation_list, ["Eco"])
        self.assertEqual(
            self.entity.supported_features,
            WaterHeaterEntityFeature.TARGET_TEMPERATURE | WaterHeaterEntityFeature.OPERATION_MODE,
        )
        with patch.object(MyUplinkWaterHeaterEntity, "available", new_callable=PropertyMock, return_value=True):
            await self.entity.async_set_temperature(50)
            await self.entity.async_set_operation_mode("Eco")
            with self.assertRaisesRegex(HomeAssistantError, "outside"):
                await self.entity.async_set_temperature(65)
            target.is_writable = False
            with self.assertRaisesRegex(HomeAssistantError, "read-only"):
                await self.entity.async_set_temperature(50)
        target.update_parameter.assert_awaited_once_with(50)
        operation.update_parameter.assert_awaited_once_with("1")
