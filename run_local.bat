@echo off
:: Local start of V2Pulse on http://localhost:8881 with the settings in env.bat (never commit env.bat).
:: 9-Dec-2026 (user: "my local host should be visible on LAN"): listens on every address, so other PCs on the LAN open
:: http://<this PC's IP>:8881 (needs the Windows Firewall rule for TCP 8881). The developer sign-in stays this-PC only.
cd /d D:\v2-pulse\v2-pulse
call D:\v2-pulse\v2-pulse\env.bat
D:\v2-pulse\v2-pulse\venv\Scripts\python.exe -m uvicorn pulse.app:app --host 0.0.0.0 --port 8881
