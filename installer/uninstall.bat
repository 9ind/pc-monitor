@echo off
setlocal

set TASK_NAME=PCMonitorAgent
set INSTALL_DIR=%LOCALAPPDATA%\PCMonitorAgent

schtasks /Delete /TN "%TASK_NAME%" /F >nul 2>&1
if exist "%INSTALL_DIR%" rmdir /s /q "%INSTALL_DIR%"

echo [OK] PC Monitor Agent was removed for the current user.
pause
