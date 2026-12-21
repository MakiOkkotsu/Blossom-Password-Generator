import unittest
from unittest.mock import Mock

from blossom import (
    BlossomApp,
    STRENGTH_COLORS,
    _strength_color,
    _strength_progress,
    _vault_entry_row_values,
    _vault_folder_choices,
)
from blossom_crypto import create_vault_entry


class VaultDisplayTests(unittest.TestCase):
    def test_folder_choices_include_saved_folders_and_current_folder(self):
        choices = _vault_folder_choices(
            ["General", "Personal", "personal"],
            "Travel",
        )

        self.assertEqual(choices, ("General", "Personal", "Travel"))

    def test_length_control_allows_eight_character_passwords(self):
        app = Mock()

        BlossomApp._on_length_change(app, "8")

        app.length_var.set.assert_called_once_with(8)
        app.len_label.configure.assert_called_once_with(
            text="Password Length: 8"
        )
        app.generate_password.assert_not_called()
        app.length_slider = Mock()
        event = Mock(widget=app.length_slider)
        BlossomApp._on_length_slider_release(app, event)
        app.length_slider.after_idle.assert_called_once_with(
            app.generate_password
        )

    def test_fractional_slider_position_rounds_to_nearest_password_length(self):
        app = Mock()

        BlossomApp._on_length_change(app, "32.7")

        app.length_var.set.assert_called_once_with(33)
        app.len_label.configure.assert_called_once_with(
            text="Password Length: 33"
        )
        app.generate_password.assert_not_called()

    def test_strength_meter_maps_minimum_length_to_zero_and_full_strength_to_max(self):
        self.assertEqual(len(STRENGTH_COLORS), 15)
        self.assertEqual(_strength_progress(52.4, 8), 0)
        self.assertEqual(_strength_color(0), STRENGTH_COLORS[0])
        self.assertEqual(_strength_progress(127, 20), 100)
        self.assertEqual(_strength_color(100), STRENGTH_COLORS[-1])

    def test_entry_table_masks_password_and_keeps_other_details(self):
        entry = create_vault_entry(
            title="Email",
            username="blossom@example.com",
            password="do-not-show-this",
            website="https://example.com",
            notes="Recovery\ncodes saved offline",
        )

        values = _vault_entry_row_values(entry)

        self.assertEqual(
            values,
            (
                "Email",
                "blossom@example.com",
                "••••••••",
                "https://example.com",
                "Recovery codes saved offline",
            ),
        )
        self.assertNotIn(entry["password"], values)


if __name__ == "__main__":
    unittest.main()
