@echo off
setlocal

REM Create the current-user logon task. Administrator rights are required.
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

powershell.exe -NoProfile -ExecutionPolicy Bypass -Command "$taskName = 'PCMonitorAgent'; $agent = Join-Path $env:LOCALAPPDATA 'PCMonitorAgent\pc-monitor-agent.exe'; $config = Join-Path $env:LOCALAPPDATA 'PCMonitorAgent\config.yaml'; $user = $env:USERDOMAIN + '\' + $env:USERNAME; $quote = [char]34; $existing = Get-ScheduledTask -TaskName $taskName -ErrorAction SilentlyContinue; if ($null -ne $existing -and $existing.State -eq 'Running') { Stop-ScheduledTask -TaskName $taskName -ErrorAction Stop; Start-Sleep -Seconds 2 }; $action = New-ScheduledTaskAction -Execute $agent -Argument ('--config ' + $quote + $config + $quote); $trigger = New-ScheduledTaskTrigger -AtLogOn -User $user; $principal = New-ScheduledTaskPrincipal -UserId $user -LogonType Interactive -RunLevel Limited; $settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable -RestartCount 999 -RestartInterval (New-TimeSpan -Minutes 1); Register-ScheduledTask -TaskName $taskName -Action $action -Trigger $trigger -Principal $principal -Settings $settings -Force | Out-Null; Start-ScheduledTask -TaskName $taskName; Start-Sleep -Seconds 5; if ((Get-ScheduledTask -TaskName $taskName).State -ne 'Running') { throw 'The Agent task did not remain running.' }; if ($null -eq (Get-CimInstance Win32_Process -Filter 'Name=''pc-monitor-agent.exe''' | Where-Object { $_.ExecutablePath -eq $agent })) { throw 'The Agent process was not started. Check agent.log.' }"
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
