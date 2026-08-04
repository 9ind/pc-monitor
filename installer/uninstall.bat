@echo off
setlocal

set INSTALL_DIR=%LOCALAPPDATA%\PCMonitorAgent
set STARTUP_FILE=%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup\PCMonitorAgent.cmd

powershell.exe -NoProfile -ExecutionPolicy Bypass -Command "$task = Get-ScheduledTask -TaskName 'PCMonitorAgent' -ErrorAction SilentlyContinue; if ($null -ne $task) { if ($task.State -eq 'Running') { Stop-ScheduledTask -TaskName 'PCMonitorAgent' -ErrorAction Stop; Start-Sleep -Seconds 2 }; Unregister-ScheduledTask -TaskName 'PCMonitorAgent' -Confirm:$false -ErrorAction Stop }; $agentPath = Join-Path $env:LOCALAPPDATA 'PCMonitorAgent\pc-monitor-agent.exe'; $agentProcesses = Get-CimInstance Win32_Process -Filter 'Name=''pc-monitor-agent.exe'''; foreach ($agentProcess in $agentProcesses) { if ($agentProcess.ExecutablePath -eq $agentPath) { Stop-Process -Id $agentProcess.ProcessId -Force } }"
if errorlevel 1 (
    echo [ERROR] Failed to stop the current-user Agent process.
    pause
    exit /b 1
)

reg delete "HKCU\Software\Microsoft\Windows\CurrentVersion\Run" /v "PCMonitorAgent" /f >nul 2>&1
if exist "%STARTUP_FILE%" del /f /q "%STARTUP_FILE%"
if exist "%INSTALL_DIR%" rmdir /s /q "%INSTALL_DIR%"
if exist "%INSTALL_DIR%" (
    echo [ERROR] Agent files could not be removed from %INSTALL_DIR%.
    pause
    exit /b 1
)

echo [OK] PC Monitor Agent was removed for the current user.
pause
