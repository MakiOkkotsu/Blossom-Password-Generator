import os
import stat
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from blossom_crypto import (
    VAULT_FORMAT_VERSION,
    create_vault_entry,
    empty_vault,
    load_vault,
    migrate_legacy_vault,
    normalize_vault,
    save_vault,
    secure_user_data_directory,
    secure_vault_file,
)


class VaultFormatTests(unittest.TestCase):
    def test_user_data_directory_has_restricted_posix_permissions(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "Blossom"
            secure_user_data_directory(path)

            if os.name != "nt":
                self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o700)

    def test_existing_vault_file_permissions_are_restricted(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "vault.enc"
            save_vault("master password", empty_vault(), path)
            if os.name != "nt":
                path.chmod(0o644)

            secure_vault_file(path)

            if os.name != "nt":
                self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)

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
            if os.name != "nt":
                self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)
            loaded = normalize_vault(load_vault("master password", path))

        self.assertEqual(loaded, vault)

    def test_failed_atomic_save_preserves_the_existing_vault(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "vault.enc"
            original_vault = {"GitHub": "secret"}
            save_vault("master password", original_vault, path)
            original_contents = path.read_bytes()

            with patch("blossom_crypto.os.replace", side_effect=OSError("replace failed")):
                with self.assertRaises(OSError):
                    save_vault("master password", {"Email": "other secret"}, path)

            self.assertEqual(path.read_bytes(), original_contents)
            self.assertEqual(load_vault("master password", path), original_vault)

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
