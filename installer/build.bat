@echo off
:: Build PC Monitor Agent executables with PyInstaller
:: Requires Python 3.8+ and: pip install pyinstaller pywin32 requests pyyaml

setlocal
cd /d "%~dp0..\agent"

echo Building interactive pc-monitor-agent.exe ...
pyinstaller --onefile --name pc-monitor-agent --add-data "config.yaml;." agent.py

echo.
echo Build complete. Output in agent\dist\
echo Copy dist\pc-monitor-agent.exe and config.yaml to installer\ directory.
pause
