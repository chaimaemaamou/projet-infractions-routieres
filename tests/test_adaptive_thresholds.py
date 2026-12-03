
import unittest

from src.adaptive_thresholds import adaptive_displacement


class TestAdaptiveThresholds(unittest.TestCase):

    def test_reference_resolution(self):

        result = adaptive_displacement(1920, 1080)

        self.assertAlmostEqual(result, 50)

    def test_half_resolution(self):

        result = adaptive_displacement(960, 540)

        self.assertAlmostEqual(result, 25)

    def test_low_resolution(self):

        result = adaptive_displacement(360, 240)

        self.assertGreater(result, 9)
        self.assertLess(result, 10)

    def test_high_resolution(self):

        result = adaptive_displacement(3840, 2160)

        self.assertAlmostEqual(result, 100)

    def test_invalid_width(self):

        with self.assertRaises(ValueError):

            adaptive_displacement(0, 240)

    def test_invalid_height(self):

        with self.assertRaises(ValueError):

            adaptive_displacement(360, -1)

    def test_invalid_reference_resolution(self):

        with self.assertRaises(ValueError):

            adaptive_displacement(
                360,
                240,
                reference_width=0
            )

    def test_invalid_reference_displacement(self):

        with self.assertRaises(ValueError):

            adaptive_displacement(
                360,
                240,
                reference_displacement=0
            )


if __name__ == "__main__":
    unittest.main()
