# Install Blossom (Windows)

## Build and publish the app (maintainer)

1. Install Python 3.9.2–3.15.
2. Download and extract the project source. Open the project folder in File Explorer, click the address bar, type `powershell`, and press Enter.
3. Paste these commands into PowerShell to create the environment and install dependencies:

   ```powershell
   python -m venv venv
   .\venv\Scripts\python.exe -m pip install -r requirements.txt
   ```

   `pip` comes with Python. The install step needs an internet connection.

4. To run the app from source, run:

   ```powershell
   .\venv\Scripts\python.exe .\blossom.py
   ```

5. To build the standalone app, run:

   ```powershell
   .\build_windows.bat
   ```

   The file is created at `dist\Blossom.exe`.
6. Publish `dist\Blossom.exe` as a GitHub Release asset so users can download it. There is currently no published release.

## Run the app (user)

1. Download `Blossom.exe` from a trusted source. A source ZIP is not a ready-to-run app.
2. Double-click `Blossom.exe`. Python and pip are not needed.
3. Optional: right-click the EXE and choose **Show more options** → **Send to** → **Desktop (create shortcut)**. To pin it to the taskbar, run Blossom, right-click its taskbar icon, and choose **Pin to taskbar**.

Blossom saves its default encrypted vault separately in `%LOCALAPPDATA%\Blossom\blossom_vault.enc`. Removing the EXE does not remove the vault.
