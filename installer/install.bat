@echo off
setlocal

set SOURCE_DIR=%~dp0
set INSTALL_DIR=%LOCALAPPDATA%\PCMonitorAgent
set STARTUP_FILE=%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup\PCMonitorAgent.cmd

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

if not exist "%SOURCE_DIR%Register-AgentTask.ps1" (
    echo [ERROR] Register-AgentTask.ps1 was not found beside this script.
    pause
    exit /b 1
)

findstr /R /C:"^[ ]*server_url:[ ]*.*<SERVER_IP>" "%SOURCE_DIR%config.yaml" >nul
if not errorlevel 1 (
    echo [ERROR] Edit config.yaml and replace ^<SERVER_IP^> with the fixed server IP first.
    pause
    exit /b 1
)

if not exist "%INSTALL_DIR%" mkdir "%INSTALL_DIR%"
copy /y "%SOURCE_DIR%pc-monitor-agent.exe" "%INSTALL_DIR%\pc-monitor-agent.exe" >nul
copy /y "%SOURCE_DIR%config.yaml" "%INSTALL_DIR%\config.yaml" >nul

powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%SOURCE_DIR%Register-AgentTask.ps1" -AgentPath "%INSTALL_DIR%\pc-monitor-agent.exe" -ConfigPath "%INSTALL_DIR%\config.yaml"
if errorlevel 1 (
    echo [ERROR] Failed to start the Agent task. Run this script as administrator and check agent.log.
    pause
    exit /b 1
)
reg delete "HKCU\Software\Microsoft\Windows\CurrentVersion\Run" /v "PCMonitorAgent" /f >nul 2>&1
if exist "%STARTUP_FILE%" del /f /q "%STARTUP_FILE%"

echo [OK] Installed for %USERNAME% in %INSTALL_DIR% and is running now.
echo [WARNING] HTTP is for local or isolated testing only. Do not use it in production.
pause
