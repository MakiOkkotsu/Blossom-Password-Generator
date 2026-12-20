# 🌸 Blossom Password Generator & Vault 🎀

Blossom is a little blossom-themed desktop app for creating passwords and keeping them in a local encrypted vault. No online account needed.

> 🌷 **Learning project:** Blossom has not had an independent security audit, so it is not a replacement for a professionally audited password manager.

## 🌸 Features

| Feature | What it does |
| --- | --- |
| 🌱 Password generator | Creates random passwords and estimates their strength. |
| 🔐 Encrypted vault | Keeps logins and notes in a master-password-protected `.enc` file. |
| 🎀 Folders | Organizes entries; only empty folders can be deleted. |
| 🔎 Password check | Checks common passwords and patterns offline, with a math-based estimate. |
| 🔍 Zoom controls | Adjust the app's widget size from 75% to 150%, or reset to 100%. |

Blossom uses Fernet encryption with keys derived by PBKDF2-HMAC-SHA256 (600,000 iterations). The `.enc` vault is encrypted JSON—not a KeePass `.kdbx` file.

## 🎀 Screenshots

The visible passwords are disposable examples made for these screenshots; do not reuse them.

### 🌱 Password generator at 75% zoom

Adjust the interface with the zoom controls. The generator shows the current password, its estimated strength, and quick vault actions.

![Blossom password generator at 75% zoom](screenshots/generator-overview.png)

### 🔎 Offline password check

The checker flags a weak example and explains its character-pool estimate and guidance. Checks run locally and are not saved or sent.

![Offline password checker showing a weak example](screenshots/password-checker.png)

### 🎛️ Generator options

Choose a password length and character groups. The generated password and strength estimate update with the settings.

![Password generator with length and character-group options](screenshots/generator-options.png)

### 🔐 Unlocking a vault

Enter the vault's master password to open it. Never share your master password.

![Vault unlock prompt](screenshots/vault-unlock.png)

### 🗂️ Vault manager

Browse folders and manage saved entries. This example shows an empty vault.

![Empty vault manager with folder and entry controls](screenshots/vault-manager-empty.png)

## 🪴 Get started

Requires Python 3.9 or later. From the project folder:

```powershell
python -m venv venv
.\venv\Scripts\python.exe -m pip install -r requirements.txt
.\venv\Scripts\python.exe .\blossom.py
```

To build the standalone Windows app, run `build_windows.bat`. Find it at `dist\Blossom.exe`.

## 🔐 Vault & password safety

- Keep your master password and a secure backup safe. Blossom cannot recover a lost master password.
- The password checker runs locally and does not save or send your password. Its bit estimate assumes random character choices; human choices are less random, so common-password and pattern warnings take priority. Its built-in list is limited and cannot check every leaked password. Clear the field when finished.
- The Windows executable is unsigned, so SmartScreen may warn. **You decide whether to trust and run it.** I do not knowingly include malicious code, but this project has not been independently audited.

### 🌼 Optional Microsoft Defender exclusion

Only if you trust the copy you built or downloaded: **Windows Security** → **Virus & threat protection** → **Manage settings** → **Add or remove exclusions** → **Add an exclusion** → **File**. Select only `Blossom.exe`. This skips Defender scanning for that file; it does not verify the app.

## 📜 License

MIT License. See [LICENSE](LICENSE).
