import tempfile
import unittest
from pathlib import Path

from blossom_crypto import (
    VAULT_FORMAT_VERSION,
    create_vault_entry,
    empty_vault,
    load_vault,
    migrate_legacy_vault,
    normalize_vault,
    save_vault,
)


class VaultFormatTests(unittest.TestCase):
    def test_legacy_password_map_migrates_to_entries(self):
        vault = normalize_vault({"GitHub": "secret"})

        self.assertEqual(vault["format_version"], VAULT_FORMAT_VERSION)
        self.assertEqual(len(vault["entries"]), 1)
        self.assertEqual(vault["entries"][0]["title"], "GitHub")
        self.assertEqual(vault["entries"][0]["password"], "secret")
        self.assertEqual(vault["entries"][0]["group"], "General")

    def test_structured_entries_keep_their_fields_and_id(self):
        entry = create_vault_entry(
            title="Email",
            username="person@example.com",
            password="secret",
            website="https://example.com",
            group="Personal",
            notes="Recovery details",
        )

        vault = normalize_vault({"format_version": VAULT_FORMAT_VERSION, "entries": [entry]})

        self.assertEqual(vault["entries"], [entry])
        self.assertIn("Personal", vault["groups"])

    def test_existing_structured_vault_adds_missing_folder_metadata(self):
        entry = create_vault_entry(title="Email", group="Personal")

        vault = normalize_vault({"format_version": VAULT_FORMAT_VERSION, "entries": [entry]})

        self.assertEqual(vault["groups"], ["General", "Personal"])

    def test_structured_vault_round_trips_through_encryption(self):
        vault = empty_vault()
        vault["entries"].append(create_vault_entry(title="Email", password="secret"))
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "vault.enc"
            save_vault("master password", vault, path)
            loaded = normalize_vault(load_vault("master password", path))

        self.assertEqual(loaded, vault)

    def test_legacy_encrypted_vault_can_be_upgraded(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "legacy.enc"
            save_vault("master password", {"GitHub": "secret"}, path)
            upgraded = normalize_vault(load_vault("master password", path))
            save_vault("master password", upgraded, path)
            loaded = normalize_vault(load_vault("master password", path))

        self.assertEqual(loaded, upgraded)

    def test_legacy_vault_moves_without_overwriting_existing_data(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            legacy = root / "Desktop" / "blossom_vault.enc"
            current = root / "AppData" / "Blossom" / "blossom_vault.enc"
            legacy.parent.mkdir()
            legacy.write_bytes(b"encrypted vault")

            self.assertTrue(migrate_legacy_vault(legacy, current))
            self.assertFalse(legacy.exists())
            self.assertEqual(current.read_bytes(), b"encrypted vault")

            legacy.write_bytes(b"newer legacy data")
            self.assertFalse(migrate_legacy_vault(legacy, current))
            self.assertEqual(legacy.read_bytes(), b"newer legacy data")
            self.assertEqual(current.read_bytes(), b"encrypted vault")


if __name__ == "__main__":
    unittest.main()
