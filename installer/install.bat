@echo off
setlocal

:: 为当前用户安装登录启动项，无需管理员权限。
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

findstr /R /C:"^[ ]*server_url:[ ]*.*<SERVER_IP>" "%SOURCE_DIR%config.yaml" >nul
if not errorlevel 1 (
    echo [ERROR] Edit config.yaml and replace ^<SERVER_IP^> with the fixed server IP first.
    pause
    exit /b 1
)

if not exist "%INSTALL_DIR%" mkdir "%INSTALL_DIR%"
copy /y "%SOURCE_DIR%pc-monitor-agent.exe" "%INSTALL_DIR%\pc-monitor-agent.exe" >nul
copy /y "%SOURCE_DIR%config.yaml" "%INSTALL_DIR%\config.yaml" >nul

(
    echo @echo off
    echo start "" /b "%INSTALL_DIR%\pc-monitor-agent.exe" --config "%INSTALL_DIR%\config.yaml"
) > "%STARTUP_FILE%"
if not exist "%STARTUP_FILE%" (
    echo [ERROR] Failed to create the current-user startup entry.
    pause
    exit /b 1
)

start "" /b "%INSTALL_DIR%\pc-monitor-agent.exe" --config "%INSTALL_DIR%\config.yaml"
echo [OK] Installed for %USERNAME% in %INSTALL_DIR% and will start at next logon.
echo [WARNING] HTTP is for local or isolated testing only. Do not use it in production.
pause
