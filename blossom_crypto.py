"""Encrypt and decrypt the password vault file."""

import base64
import json
import os
from pathlib import Path

from cryptography.fernet import Fernet, InvalidToken
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

VAULT_PATH = Path.home() / "Desktop" / "blossom_vault.enc"
KDF_ITERATIONS = 600_000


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
    """Read a vault file and decrypt its saved account/password data."""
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


__all__ = ["VAULT_PATH", "InvalidToken", "derive_key", "vault_exists", "load_vault", "save_vault"]