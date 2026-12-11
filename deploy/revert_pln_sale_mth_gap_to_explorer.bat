@echo off
rem Run ON the V2Pulse server: BGT vs LYSP SALE GAP (pln-sale-mth-gap) opens the MIS explorer again, not the Masters page.
cd /d "%~dp0.."
call env.bat
pgsql\bin\psql.exe -w -v ON_ERROR_STOP=1 -f deploy\revert_pln_sale_mth_gap_to_explorer.sql -d "%PULSE_DATABASE_OWNER_URL%"
pause
