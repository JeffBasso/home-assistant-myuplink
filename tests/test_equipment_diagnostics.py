"""Synthetic regression coverage for loop measurement provenance."""

from types import SimpleNamespace
from unittest import TestCase

from custom_components.myuplink.equipment_entities import loop_temperature_difference


class LoopTemperatureDifferenceTests(TestCase):
    def setUp(self):
        self.device = SimpleNamespace(id="synthetic", parameters_fresh=True)
        self.entering = SimpleNamespace(value=19.5, unit="°C", timestamp="sample-a")
        self.leaving = SimpleNamespace(value=16, unit="°C", timestamp="sample-b")
        self.model = SimpleNamespace(parameter_sources={
            960445: (self.device, self.entering),
            960446: (self.device, self.leaving),
        })

    def test_calculated_value_retains_provenance(self):
        sample = loop_temperature_difference(self.model)
        self.assertEqual(sample["value"], 3.5)
        self.assertEqual(sample["measurement_kind"], "calculated")
        self.assertEqual(sample["source_parameter_ids"], [960445, 960446])
        self.assertEqual(sample["source_timestamps"], ["sample-a", "sample-b"])

    def test_invalid_units_nonfinite_and_stale_points_remain_unavailable(self):
        for unit in ("", "°F", "rpm"):
            with self.subTest(unit=unit):
                self.leaving.unit = unit
                self.assertIsNone(loop_temperature_difference(self.model))
        self.leaving.unit = "°C"
        self.leaving.value = float("nan")
        self.assertIsNone(loop_temperature_difference(self.model))
        self.leaving.value = 16
        self.device.parameters_fresh = False
        self.assertIsNone(loop_temperature_difference(self.model))
