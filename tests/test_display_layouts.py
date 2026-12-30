import unittest

from vdl.display.layouts import (
    FORM_FACTOR_LAYOUTS,
    get_form_factor_layout,
    get_supported_form_factors,
)


class FormFactorLayoutTests(unittest.TestCase):

    def test_all_six_device_types_are_supported(self):
        expected = {
            "phone",
            "tablet",
            "laptop",
            "workstation",
            "television",
            "console",
        }
        self.assertEqual(set(get_supported_form_factors()), expected)

    def test_every_device_has_a_valid_layout(self):
        for device_type, layout in FORM_FACTOR_LAYOUTS.items():
            with self.subTest(device_type=device_type):
                self.assertEqual(layout.device_type, device_type)
                self.assertGreater(layout.aspect_ratio, 0)
                self.assertTrue(layout.frame_style)
                self.assertTrue(layout.navigation_mode)
                self.assertTrue(layout.orientation)

    def test_phone_uses_portrait_touch_layout(self):
        layout = get_form_factor_layout("phone")
        self.assertEqual(layout.orientation, "portrait")
        self.assertEqual(layout.navigation_mode, "touch")

    def test_tablet_supports_adaptive_orientation(self):
        layout = get_form_factor_layout("tablet")
        self.assertEqual(layout.orientation, "adaptive")

    def test_laptop_and_workstation_use_desktop_controls(self):
        for device_type in ("laptop", "workstation"):
            with self.subTest(device_type=device_type):
                layout = get_form_factor_layout(device_type)
                self.assertEqual(layout.navigation_mode, "keyboard_mouse")
                self.assertEqual(layout.orientation, "landscape")

    def test_television_uses_remote_navigation(self):
        layout = get_form_factor_layout("television")
        self.assertEqual(layout.navigation_mode, "remote")

    def test_console_uses_controller_navigation(self):
        layout = get_form_factor_layout("console")
        self.assertEqual(layout.navigation_mode, "controller")

    def test_unknown_device_type_is_rejected(self):
        with self.assertRaises(ValueError):
            get_form_factor_layout("spaceship")


if __name__ == "__main__":
    unittest.main()
