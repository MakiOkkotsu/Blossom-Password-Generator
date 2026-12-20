import unittest
from unittest.mock import Mock

from blossom import BlossomApp, _vault_entry_row_values, _vault_folder_choices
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
        app.generate_password.assert_called_once_with()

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
