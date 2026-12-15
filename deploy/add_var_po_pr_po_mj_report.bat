@echo off
rem Run ON the V2Pulse server: files "PR vs PO vs GRC vs OTB · MAJ-CAT (DEL MONTH)" under B&M > PO RAISING (Detailed).
cd /d "%~dp0.."
call env.bat
pgsql\bin\psql.exe "%PULSE_DATABASE_OWNER_URL%" -v ON_ERROR_STOP=1 -f deploy\add_var_po_pr_po_mj_report.sql
pause
