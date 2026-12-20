# 🌸 Blossom Password Generator & Encrypted Vault

Blossom is a desktop password generator with a local encrypted vault and optional YubiKey static-password support. It is built with Python, CustomTkinter, `secrets`, and Fernet encryption.

> **Learning project:** Blossom demonstrates password generation, encryption, and hardware-token concepts. It is not an audited replacement for a professional password manager.

## Features

- **Password generator:** Creates passwords with Python's `secrets` module. Choose a length and whether to include uppercase letters, lowercase letters, numbers, and symbols. The generator includes at least one character from each selected group.
- **Clipboard auto-clear:** The Copy button starts a visible 30-second countdown. When it ends, or when the app closes, Blossom clears the clipboard only if it still contains the password Blossom copied.
- **Strength estimate:** Shows estimated strength in bits and rough average guessing times. The examples use 10 guesses per second and 1 trillion guesses per second; real-world rates vary widely.
- **Bits & Strength tab:** Explains how the estimate works and why longer, randomly generated passwords are harder to guess.
- **Encrypted vault files:** Create or open a `.enc` file at a location you choose. Blossom encrypts saved account/password entries using PBKDF2-HMAC-SHA256 with 600,000 iterations and Fernet authenticated encryption. The default save location is `~/Desktop/blossom_vault.enc`.
- **YubiKey static password:** Select OTP Slot 1 (short press) or Slot 2 (long press) to type the current password. Static passwords are limited to 38 characters and require the `ykman` command-line tool.
- **Kawaii interface:** Pink and light-blue desktop UI with password generation, clipboard copy, vault, and YubiKey controls.

## Requirements

- Python 3.9 or later
- Packages listed in `requirements.txt`
- Optional: a YubiKey and YubiKey Manager (`ykman`) for writing to an OTP slot

## Install and run

From the project directory, create and activate a virtual environment, then install the packages:

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python blossom.py
```

If PowerShell prevents environment activation, you can run the app with the environment's Python directly:

```powershell
.\venv\Scripts\python.exe -m pip install -r requirements.txt
.\venv\Scripts\python.exe .\blossom.py
```

## Build a standalone Windows app

Double-click `build_windows.bat` (or run it from a terminal). PyInstaller packages Blossom and its dependencies as a standalone executable with the pink blossom icon:

```text
build_windows.bat
```

The result is `dist\Blossom.exe`. Attach this file to a GitHub Release so people can download it without installing Python. Users can also download the source from GitHub and run it with Python.

> **Unsigned release:** The release binary is not code-signed. Windows SmartScreen may show an “unknown publisher” or “Windows protected your PC” warning. This warning is due to the missing digital signature; it is not proof that the app is safe. Download only from a source you trust. The MIT license does not sign the program or change Windows trust warnings.

Each user's vault file is created separately on their computer; do not distribute vault files. The YubiKey feature also requires YubiKey Manager (`ykman`) to be installed on the user's computer.

## Using the app

1. Choose password length and character groups in the **Generator** tab.
2. Select **Generate** to create a password. Use **Copy** to copy it to your clipboard; the countdown below the button shows when Blossom will clear it.
3. Select **Create / Save Encrypted Vault File** to choose a `.enc` file and save the current password under an account name. When creating a vault, choose and confirm a master password.
4. Select **Open & Unlock Encrypted Vault File** to choose a vault and enter its master password.
5. To write the generated password to a YubiKey, select **Slot 1** or **Slot 2**, then choose the write action and confirm.
6. Visit **Bits & Strength** for an explanation of the strength estimate.

## Security notes

- Keep your vault master password safe. Blossom cannot recover it if it is lost. Keep a secure backup of the `.enc` file.
- The copied password remains available to other apps until the 30-second timer expires. If the clipboard changes first, Blossom leaves the newer content untouched.
- The YubiKey action configures a static password in the chosen OTP slot. It overwrites that slot's existing configuration. Do not select a slot that contains something you need.
- YubiKey static-password writing is separate from vault encryption. The YubiKey does not unlock the vault or serve as its encryption key.
- The displayed crack times are educational estimates, not guarantees. They assume a random password and repeated guesses. Online services usually limit login attempts; offline guessing speed depends on the system protecting the password.
- AI can help prioritize guesses for common human-created passwords, but there is no universal AI cracking speed. Random, unique passwords are much harder to predict. Estimates do not protect against phishing, malware, or password reuse.

## Project structure

```text
Blossom-Password-Generator/
├── .gitignore
├── LICENSE                # MIT License
├── requirements.txt
├── README.md
├── blossom_guide.html     # Optional standalone project guide
├── assets/
│   └── blossom.ico        # Pink blossom app and window icon
├── blossom_crypto.py      # Creates, encrypts, and opens vault files
├── blossom_yubikey.py     # Writes static passwords to OTP Slot 1 or 2
├── blossom_generator.py   # Generates passwords and estimates strength
├── blossom.py             # Desktop GUI entry point
└── build_windows.bat      # Builds dist\Blossom.exe
```
