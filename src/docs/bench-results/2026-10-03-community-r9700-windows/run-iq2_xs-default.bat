@echo off
title Chgent IQ2_XS (default)
cd /d "D:\AI\Chgent\Chgent-main\Chgent-main"
"D:\AI\Chgent\Chgent-main\Chgent-main\.venv\Scripts\python.exe" "D:\AI\Chgent\Chgent-main\Chgent-main\serve\server.py" "--engine" "chgent" "--config" "D:\AI\Chgent\Chgent-main\Chgent-main\chgent-iq2_xs.json" "--port" "8080" "--open"
if errorlevel 1 pause
