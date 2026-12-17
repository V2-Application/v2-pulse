@echo off
title Inter Store Transfer Plan
cd /d "%~dp0automation"
:again
python ist_plan.py
echo.
set /p more=Another store? (Y/N): 
if /i "%more%"=="Y" goto again
