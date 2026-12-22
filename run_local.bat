@echo off
:: Local start of V2Pulse on http://localhost:8881 with the settings in env.bat (never commit env.bat).
:: 9-Dec-2026 (user: "my local host should be visible on LAN"): listens on every address, so other PCs on the LAN open
:: http://<this PC's IP>:8881 (needs the Windows Firewall rule for TCP 8881). The developer sign-in stays this-PC only.
cd /d "%~dp0"
call "%~dp0env.bat"
"%~dp0venv\Scripts\python.exe" -m uvicorn pulse.app:app --host 0.0.0.0 --port 8881
