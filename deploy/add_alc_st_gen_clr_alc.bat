@echo off
rem Run ON the V2Pulse server: files the ST-GEN-CLR ALC report next to the GEN-CLR report in the Allocation library.
cd /d "%~dp0.."
call env.bat
pgsql\bin\psql.exe "%PULSE_DATABASE_OWNER_URL%" -v ON_ERROR_STOP=1 -f deploy\add_alc_st_gen_clr_alc.sql
pause
