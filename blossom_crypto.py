"""Encrypt and decrypt the password vault file."""

import base64
import json
import os
import shutil
import sys
from pathlib import Path
from uuid import uuid4

from cryptography.fernet import Fernet, InvalidToken
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

def get_user_data_directory() -> Path:
    """Return Blossom's per-user application data directory."""
    if os.name == "nt":
        local_app_data = os.environ.get("LOCALAPPDATA")
        if local_app_data:
            return Path(local_app_data) / "Blossom"
        return Path.home() / "AppData" / "Local" / "Blossom"
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "Blossom"
    data_home = os.environ.get("XDG_DATA_HOME")
    if data_home:
        return Path(data_home) / "Blossom"
    return Path.home() / ".local" / "share" / "Blossom"


USER_DATA_DIRECTORY = get_user_data_directory()
VAULT_PATH = USER_DATA_DIRECTORY / "blossom_vault.enc"
LEGACY_VAULT_PATH = Path.home() / "Desktop" / "blossom_vault.enc"
KDF_ITERATIONS = 600_000
VAULT_FORMAT_VERSION = 2


def migrate_legacy_vault(
    legacy_path: Path = LEGACY_VAULT_PATH,
    current_path: Path = VAULT_PATH,
) -> bool:
    """Move the old Desktop vault without overwriting a vault in the new location."""
    if not legacy_path.exists() or current_path.exists():
        return False

    current_path.parent.mkdir(parents=True, exist_ok=True)
    destination_created = False
    try:
        with legacy_path.open("rb") as source:
            destination_fd = os.open(
                str(current_path),
                os.O_WRONLY | os.O_CREAT | os.O_EXCL,
                0o600,
            )
            destination_created = True
            with os.fdopen(destination_fd, "wb") as destination:
                shutil.copyfileobj(source, destination)
                destination.flush()
                os.fsync(destination.fileno())
        legacy_path.unlink()
    except OSError:
        if destination_created:
            current_path.unlink()
        raise
    return True


def create_vault_entry(
    title: str = "",
    username: str = "",
    password: str = "",
    website: str = "",
    group: str = "General",
    notes: str = "",
) -> dict:
    """Make a new structured vault entry with a unique ID."""
    return {
        "id": uuid4().hex,
        "title": title,
        "username": username,
        "password": password,
        "website": website,
        "group": group,
        "notes": notes,
    }


def empty_vault() -> dict:
    """Create an empty vault in the current data format."""
    return {"format_version": VAULT_FORMAT_VERSION, "groups": ["General"], "entries": []}


def normalize_vault(data: dict) -> dict:
    """Upgrade old account/password maps and validate structured vault data."""
    if not isinstance(data, dict):
        raise ValueError("Vault data must be an object.")

    if data.get("format_version") == VAULT_FORMAT_VERSION and "entries" in data:
        entries = data["entries"]
        if not isinstance(entries, list):
            raise ValueError("Vault entries must be a list.")

        normalized = empty_vault()
        groups = data.get("groups", ["General"])
        if not isinstance(groups, list) or not all(isinstance(group, str) for group in groups):
            raise ValueError("Vault folders must be a list of names.")

        normalized["groups"] = []
        seen_groups = set()
        for group in groups:
            name = group.strip()
            if name and name.casefold() not in seen_groups:
                normalized["groups"].append(name)
                seen_groups.add(name.casefold())

        if "general" not in seen_groups:
            normalized["groups"].append("General")
            seen_groups.add("general")

        seen_ids = set()
        for entry in entries:
            if not isinstance(entry, dict):
                raise ValueError("Each vault entry must be an object.")

            entry_id = entry.get("id")
            if not isinstance(entry_id, str) or not entry_id or entry_id in seen_ids:
                raise ValueError("Vault entries must have unique IDs.")

            fields = {}
            for name, default in (
                ("title", ""),
                ("username", ""),
                ("password", ""),
                ("website", ""),
                ("group", "General"),
                ("notes", ""),
            ):
                value = entry.get(name, default)
                if not isinstance(value, str):
                    raise ValueError(f"Vault entry field '{name}' must be text.")
                fields[name] = value
            fields["group"] = fields["group"].strip() or "General"

            seen_ids.add(entry_id)
            if fields["group"].casefold() not in seen_groups:
                normalized["groups"].append(fields["group"])
                seen_groups.add(fields["group"].casefold())
            normalized["entries"].append({"id": entry_id, **fields})
        return normalized

    normalized = empty_vault()
    for title, password in data.items():
        if not isinstance(title, str) or not isinstance(password, str):
            raise ValueError("This vault uses an unsupported data format.")
        normalized["entries"].append(create_vault_entry(title=title, password=password))

    return normalized


def derive_key(master_password: str, salt: bytes) -> bytes:
    """Turn the master password into the key Fernet needs."""
    kdf = PBKDF2HMAC(
        algorithm=hashes.SHA256(),
        length=32,
        salt=salt,
        iterations=KDF_ITERATIONS,
    )
    return base64.urlsafe_b64encode(kdf.derive(master_password.encode("utf-8")))


def vault_exists(path: Path = VAULT_PATH) -> bool:
    """Check whether a vault file already exists."""
    return path.exists()


def load_vault(master_password: str, path: Path = VAULT_PATH) -> dict:
    """Read a vault file and decrypt its saved data."""
    if not path.exists():
        return {}
    raw = json.loads(path.read_text(encoding="utf-8"))
    # The salt is stored beside the encrypted data so the same key can be derived later.
    salt = base64.b64decode(raw["salt"])
    key = derive_key(master_password, salt)
    decrypted = Fernet(key).decrypt(raw["token"].encode("utf-8"))
    return json.loads(decrypted.decode("utf-8"))


def save_vault(master_password: str, data: dict, path: Path = VAULT_PATH) -> None:
    """Encrypt the vault data and write it to the chosen file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    # A new random salt is used each time the vault is saved.
    salt = os.urandom(16)
    key = derive_key(master_password, salt)
    token = Fernet(key).encrypt(json.dumps(data, indent=2).encode("utf-8"))
    payload = {
        "salt": base64.b64encode(salt).decode("utf-8"),
        "token": token.decode("utf-8"),
    }
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")


__all__ = [
    "VAULT_PATH",
    "USER_DATA_DIRECTORY",
    "LEGACY_VAULT_PATH",
    "InvalidToken",
    "get_user_data_directory",
    "migrate_legacy_vault",
    "create_vault_entry",
    "empty_vault",
    "normalize_vault",
    "derive_key",
    "vault_exists",
    "load_vault",
    "save_vault",
]