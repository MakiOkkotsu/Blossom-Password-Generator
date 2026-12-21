# Install Blossom (Windows)

## Build and publish the app

1. Install Python 3.9.2–3.15.
2. Download and extract the project source. In File Explorer, open the project folder, right-click an empty area, and choose **Open in Terminal**.
3. Paste these commands into PowerShell to create the environment and install dependencies:

   ```powershell
   python -m venv venv
   .\venv\Scripts\python.exe -m pip install -r requirements.txt
   ```

   `pip` comes with Python. The install step needs an internet connection.

4. Optional: scan the pinned dependencies for known advisories:

   ```powershell
   .\venv\Scripts\python.exe -m pip install pip-audit
   .\venv\Scripts\python.exe -m pip_audit -r requirements.txt
   ```

5. To build the standalone app, run:

   ```powershell
   .\build_windows.bat
   ```

6. To run the app from source, run:

   ```powershell
   .\venv\Scripts\python.exe .\blossom.py
   ```

7. The file is created at `dist\Blossom.exe`.

 Optional: right-click the EXE and choose **Show more options** → **Send to** → **Desktop (create shortcut)**. To pin it to the taskbar, run Blossom, right-click its taskbar icon, and choose **Pin to taskbar**.

Blossom saves its default encrypted vault separately in `%LOCALAPPDATA%\Blossom\blossom_vault.enc`. Removing the EXE does not remove the vault.
