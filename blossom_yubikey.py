"""Write a password to a YubiKey's static-password OTP slot."""

import shutil
import subprocess

MAX_STATIC_PASSWORD_LENGTH = 38
MAX_SLOT2_LENGTH = MAX_STATIC_PASSWORD_LENGTH


def is_ykman_available() -> bool:
    """Check whether the YubiKey Manager command is installed."""
    return shutil.which("ykman") is not None


def write_static_password(
    password: str, slot: int, keyboard_layout: str = "US"
) -> tuple[bool, str]:
    """Use ykman to write the password to Slot 1 or Slot 2."""
    if slot not in (1, 2):
        return False, "YubiKey static password slot must be 1 or 2."
    if len(password) > MAX_STATIC_PASSWORD_LENGTH:
        return False, f"YubiKey static password slots support at most {MAX_STATIC_PASSWORD_LENGTH} characters."
    if not is_ykman_available():
        return False, "ykman CLI not found. Install yubikey-manager first."

    try:
        # Send the secret through stdin so it does not appear in the process arguments.
        subprocess.run(
            [
                "ykman",
                "otp",
                "static",
                "--keyboard-layout",
                keyboard_layout,
                "--force",
                str(slot),
            ],
            input=password + "\n",
            check=True,
            capture_output=True,
            text=True,
        )
        press = "short-press" if slot == 1 else "long-press"
        return True, f"Wrote password to YubiKey Slot {slot} ({press} to auto-type)."
    except subprocess.CalledProcessError as err:
        detail = (err.stderr or err.stdout or "Unknown YubiKey error").strip()
        return False, detail


def write_static_slot2(password: str, keyboard_layout: str = "US") -> tuple[bool, str]:
    """Keep the original Slot 2 helper available for existing callers."""
    return write_static_password(password, slot=2, keyboard_layout=keyboard_layout)