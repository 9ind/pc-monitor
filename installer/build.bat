@echo off
:: Build PC Monitor Agent executables with PyInstaller
:: Requires Python 3.8+ and: pip install pyinstaller pywin32 requests pyyaml

setlocal
cd /d "%~dp0..\agent"

echo Building pc-monitor-agent.exe ...
pyinstaller --onefile --name pc-monitor-agent --add-data "config.yaml;." agent.py

echo Building pc-monitor-service.exe ...
pyinstaller --onefile --name pc-monitor-service --add-data "config.yaml;." ^
  --hidden-import win32timezone ^
  --hidden-import win32api ^
  --hidden-import win32service ^
  --hidden-import win32serviceutil ^
  --hidden-import servicemanager ^
  service.py

echo.
echo Build complete. Output in agent\dist\
echo Copy dist\pc-monitor-service.exe and config.yaml to installer\ directory.
pause
