@echo off
setlocal

:: Installs an interactive per-user agent. No administrator rights are required.
:: The task starts only while the current user is logged on, so it can observe
:: that user's keyboard/mouse idle time rather than Session 0 service input.
set TASK_NAME=PCMonitorAgent
set SOURCE_DIR=%~dp0
set INSTALL_DIR=%LOCALAPPDATA%\PCMonitorAgent

echo ========================================
echo   PC Monitor Agent ^(current user^)
echo ========================================

if not exist "%SOURCE_DIR%pc-monitor-agent.exe" (
    echo [ERROR] pc-monitor-agent.exe was not found beside this script.
    pause
    exit /b 1
)

if not exist "%SOURCE_DIR%config.yaml" (
    echo [ERROR] config.yaml was not found. Copy and configure the example first.
    pause
    exit /b 1
)

if not exist "%INSTALL_DIR%" mkdir "%INSTALL_DIR%"
copy /y "%SOURCE_DIR%pc-monitor-agent.exe" "%INSTALL_DIR%\pc-monitor-agent.exe" >nul
copy /y "%SOURCE_DIR%config.yaml" "%INSTALL_DIR%\config.yaml" >nul

schtasks /Create /TN "%TASK_NAME%" /TR "\"%INSTALL_DIR%\pc-monitor-agent.exe\" --config \"%INSTALL_DIR%\config.yaml\"" /SC ONLOGON /RU "%USERNAME%" /IT /RL LIMITED /F
if %errorlevel% neq 0 (
    echo [ERROR] Failed to create the interactive logon task.
    pause
    exit /b 1
)

schtasks /Run /TN "%TASK_NAME%" >nul 2>&1
echo [OK] Installed for %USERNAME% in %INSTALL_DIR%
echo [WARNING] HTTP is for local or isolated testing only. Do not use it in production.
pause
