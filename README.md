# 🌸 Blossom Password Generator & Vault 🎀

Blossom is a local desktop password generator and encrypted vault. No online account needed. The generator offers lengths from 8 to 64 characters; **8 characters is allowed for educational purposes only and is not recommended for real accounts.**

> 🌷 **Learning project:** Blossom has not had an independent security audit, so it is not a replacement for a professionally audited password manager.

## 🌸 Features

| Feature | What it does |
| --- | --- |
| 🌱 Password generator | Creates random passwords from 8 to 64 characters and estimates their strength. The 8-character minimum is educational only, not recommended for real accounts. |
| 🔐 Encrypted vault | Keeps logins and notes in a master-password-protected `.enc` file. |
| 🗂️ Vault workspace | Browse folders and a searchable entry table; choose an existing folder from the entry editor's dropdown. Passwords stay masked in the list. |
| 🔎 Password check | Checks common passwords and patterns offline, with a math-based estimate. |


Blossom uses Fernet encryption with keys derived by PBKDF2-HMAC-SHA256 (600,000 iterations). The `.enc` vault is encrypted JSON.

## 📦 Project modules

| Module | Purpose |
| --- | --- |
| `blossom.py` | Starts the classic, resizable desktop interface, generator, checker, and vault manager with an existing-folder dropdown in the entry editor. |
| `blossom_generator.py` | Uses Python's `secrets` module to generate passwords and estimate their strength. The module accepts lengths from 8 to 128; its 8-character minimum is educational only and not recommended for real accounts. The app exposes 8 to 64. |
| `blossom_password_checker.py` | Checks entered passwords locally for common passwords and predictable patterns, then provides a math-based estimate and cautions that 8 characters is not recommended for real accounts. |
| `blossom_crypto.py` | Handles local vault encryption, decryption, migration, and file permissions. |

## 🎀 Screenshots

The visible passwords are disposable examples made for these screenshots; do not reuse them.

### 🌱 Password generator

The main screen generates a password, shows its strength estimate, and provides quick vault actions. The password-options panel lets users select a length and character groups.

![Blossom password generator](screenshots/generator-overview.png)

### 🔎 Bits & Strength

This tab explains what entropy bits mean and how Blossom estimates password strength. Its optional checker evaluates a password locally; entered text is not saved or sent.

![Offline password checker showing a weak example](screenshots/password-checker.png)

### ⚠️ Example password check

The example word “blossom” is flagged as weak. The checker combines a character-pool estimate with warnings about common words and patterns; it is a guide, not a guarantee of safety. The screenshot's length guidance predates the clearer warning now shown in the app: 8-character passwords are allowed for education only and are not recommended for real accounts.

![Password checker flags a weak example and recommends a longer password](screenshots/password-checker-result.png)

### 🎛️ Password options

Choose a length from 8 to 64 and select character groups. Eight characters is available for educational purposes only and is not recommended for real accounts; choose a longer, unique password.

![Password generator with length and character-group options](screenshots/generator-options.png)

### 🔐 Unlocking a vault

This prompt asks for the master password used to unlock the selected encrypted vault. The screenshot contains no entered password; never share your master password.

![Vault unlock prompt](screenshots/vault-unlock.png)

### 🗂️ Vault manager

The vault manager organizes saved logins into folders and a searchable entry list. The example is empty; saved passwords stay masked in the table. Entry forms let users select an existing folder; create folders first with **New Folder**.

![Empty vault manager with folder and entry controls](screenshots/vault-manager-empty.png)

### 📂 Choosing a folder for an entry

The **Folder** dropdown selects a folder already saved in the vault, such as **General** or **facebook**. To use a new folder, create it in the vault manager first with **New Folder**.

![Add Entry form with the saved-folder dropdown](screenshots/folder-dropdown.png)

### 📋 Clipboard timer

After copying a generated password, Blossom shows a countdown and clears it from the clipboard after 30 seconds. If another app changes the clipboard first, Blossom leaves that newer content untouched.

![Generated password copied with the clipboard countdown visible](screenshots/clipboard-timer.png)

## 🪴 Get started

For step-by-step installation and usage instructions, see:

- [How to Install Blossom](HOW_TO_INSTALL.md)
- [Blossom Setup and Use Guide](blossom_guide.html)

## Optional dependency audit

To scan the pinned dependencies for known advisories, install `pip-audit` and run:

```powershell
.\venv\Scripts\python.exe -m pip install pip-audit
.\venv\Scripts\python.exe -m pip_audit -r requirements.txt
```

## 🔐 Vault & password safety

- Keep your master password and a secure backup safe. Blossom cannot recover a lost master password.
- Vault files are restricted to your account plus trusted Windows system accounts. Custom vault files are restricted individually; the app does not change permissions on their parent folders.
- The password checker runs locally and does not save or send your password. Its bit estimate assumes random character choices; human choices are less random, so common-password and pattern warnings take priority. Its built-in list is limited and cannot check every leaked password. Clear the field when finished.
- The Windows executable is unsigned, so SmartScreen may warn. **You decide whether to trust and run it.** I do not knowingly include malicious code, but this project has not been independently audited.

### 🌼 Optional Microsoft Defender exclusion if app is blocked.

**Windows Security** → **Virus & threat protection** → **Manage settings** → **Add or remove exclusions** → **Add an exclusion** → **File**. Select only `Blossom.exe`. This skips Defender scanning for that file; it does not verify the app. Disclaimer: I would never use malicious code but do this at your own risk.

## 📜 License

MIT License. See [LICENSE](LICENSE).
