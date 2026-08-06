param(
    [string]$ConfigPath = (Join-Path $PSScriptRoot "deployment-config.ps1"),
    [string]$InstallRoot = "C:\ProgramData\PCMonitorServer"
)

$ErrorActionPreference = "Stop"

function Assert-Administrator {
    $identity = [Security.Principal.WindowsIdentity]::GetCurrent()
    $principal = New-Object Security.Principal.WindowsPrincipal($identity)
    if (!$principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
        throw "Run this script from an elevated PowerShell window."
    }
}

function Assert-ConfiguredValue([string]$Name, [string]$Value) {
    if ([string]::IsNullOrWhiteSpace($Value) -or $Value.Contains("<")) {
        throw "$Name must be filled in deployment-config.ps1."
    }
}

Assert-Administrator
if (!(Test-Path $ConfigPath)) {
    throw "Create deployment-config.ps1 from deployment-config.example.ps1 first."
}

. $ConfigPath
if ($null -eq $DeploymentConfig) {
    throw "deployment-config.ps1 must define `$DeploymentConfig."
}

Assert-ConfiguredValue "ServerAddress" $DeploymentConfig.ServerAddress
[void][System.Net.IPAddress]::Parse($DeploymentConfig.ServerAddress)
if ($DeploymentConfig.ServerPort -lt 1 -or $DeploymentConfig.ServerPort -gt 65535) {
    throw "ServerPort must be between 1 and 65535."
}
if ($DeploymentConfig.AgentNetworks.Count -eq 0 -or $DeploymentConfig.DashboardAllowedIPs.Count -eq 0) {
    throw "AgentNetworks and DashboardAllowedIPs must both contain at least one value."
}
$DeploymentConfig.AgentNetworks | ForEach-Object { Assert-ConfiguredValue "AgentNetworks" $_ }
$DeploymentConfig.DashboardAllowedIPs | ForEach-Object { Assert-ConfiguredValue "DashboardAllowedIPs" $_ }
Assert-ConfiguredValue "DataDirectory" $DeploymentConfig.DataDirectory
Assert-ConfiguredValue "BackupDirectory" $DeploymentConfig.BackupDirectory

$releaseRoot = Split-Path (Split-Path $PSScriptRoot -Parent) -Parent
$pythonInstaller = Join-Path $releaseRoot "runtimes\python-3.10.11-amd64.exe"
$serverSource = Join-Path $releaseRoot "server"
$wheelhouse = Join-Path $releaseRoot "wheelhouse\server"
if (!(Test-Path $pythonInstaller) -or !(Test-Path $serverSource) -or !(Test-Path $wheelhouse)) {
    throw "Release contents are incomplete. Run Verify-Release.ps1 before installation."
}
& (Join-Path $PSScriptRoot "Verify-Release.ps1") -ReleaseRoot $releaseRoot

if (Test-Path (Join-Path $InstallRoot "config\server.env")) {
    throw "An existing PC Monitor Server installation was found at $InstallRoot. Uninstall it or choose another InstallRoot."
}

$pythonHome = Join-Path $InstallRoot "python"
$runtimePath = Join-Path $InstallRoot "runtime"
$appTarget = Join-Path $InstallRoot "app\server"
$scriptsTarget = Join-Path $InstallRoot "scripts"
$logDirectory = Join-Path $InstallRoot "logs"
New-Item -ItemType Directory -Force -Path $InstallRoot, (Split-Path $appTarget), $scriptsTarget, $logDirectory, $DeploymentConfig.DataDirectory, $DeploymentConfig.BackupDirectory | Out-Null
Copy-Item -LiteralPath $serverSource -Destination $appTarget -Recurse -Force
Copy-Item -Path (Join-Path $PSScriptRoot "*") -Destination $scriptsTarget -Recurse -Force
Copy-Item -LiteralPath $pythonInstaller -Destination (Join-Path $scriptsTarget "python-3.10.11-amd64.exe") -Force

& icacls $DeploymentConfig.DataDirectory /inheritance:r /grant:r "*S-1-5-18:(OI)(CI)F" "*S-1-5-32-544:(OI)(CI)F" | Out-Null
& icacls $DeploymentConfig.BackupDirectory /inheritance:r /grant:r "*S-1-5-18:(OI)(CI)F" "*S-1-5-32-544:(OI)(CI)F" | Out-Null

$installerArguments = @(
    "/quiet",
    "InstallAllUsers=1",
    "TargetDir=`"$pythonHome`"",
    "Include_pip=1",
    "Include_launcher=0",
    "Shortcuts=0"
) -join " "
$runtimePython = Join-Path $pythonHome "python.exe"
if (!(Test-Path $runtimePython)) {
    $process = Start-Process -FilePath $pythonInstaller -ArgumentList $installerArguments -Wait -PassThru
    if ($process.ExitCode -eq 1603) {
        $process = Start-Process -FilePath $pythonInstaller -ArgumentList @("/quiet", "/repair") -Wait -PassThru
    }
    if ($process.ExitCode -ne 0 -or !(Test-Path $runtimePython)) {
        throw "Offline Python installation failed with exit code $($process.ExitCode)."
    }
}

& $runtimePython -m venv $runtimePath
$runtimePython = Join-Path $runtimePath "Scripts\python.exe"
& $runtimePython -m pip install --no-index --find-links $wheelhouse -r (Join-Path $appTarget "requirements.lock")
if ($LASTEXITCODE -ne 0) {
    throw "Offline server dependency installation failed."
}

$environmentPath = Join-Path $InstallRoot "config\server.env"
New-Item -ItemType Directory -Force -Path (Split-Path $environmentPath) | Out-Null
$dashboardIps = @($DeploymentConfig.DashboardAllowedIPs) + @($DeploymentConfig.ServerAddress) | Select-Object -Unique
$environmentValues = @(
    "PC_MONITOR_DB=$($DeploymentConfig.DataDirectory)\pc_monitor.db",
    "PC_MONITOR_AGENT_NETWORKS=$($DeploymentConfig.AgentNetworks -join ',')",
    "PC_MONITOR_DASHBOARD_ALLOWED_IPS=$($dashboardIps -join ',')",
    "PC_MONITOR_ENFORCE_ACCESS_CONTROL=1",
    "PC_MONITOR_TIMEZONE=Asia/Shanghai",
    "PC_MONITOR_BIND_HOST=0.0.0.0",
    "PC_MONITOR_PORT=$($DeploymentConfig.ServerPort)",
    "PC_MONITOR_BACKUP_DIR=$($DeploymentConfig.BackupDirectory)",
    "PC_MONITOR_BACKUP_RETENTION_DAYS=$($DeploymentConfig.BackupRetentionDays)"
)
[IO.File]::WriteAllLines($environmentPath, $environmentValues, [Text.UTF8Encoding]::new($false))

$environmentValues | ForEach-Object {
    $name, $value = $_ -split "=", 2
    Set-Item -Path "Env:$name" -Value $value
}
Push-Location $appTarget
try {
    & $runtimePython -c "from access_control import AccessPolicy; AccessPolicy.from_environment().validate()"
    if ($LASTEXITCODE -ne 0) {
        throw "Access-control configuration is invalid."
    }
} finally {
    Pop-Location
}

$remoteAddresses = @($DeploymentConfig.AgentNetworks) + @($dashboardIps)
Get-NetFirewallRule -DisplayName "PC Monitor Server HTTP" -ErrorAction SilentlyContinue | Remove-NetFirewallRule
New-NetFirewallRule -DisplayName "PC Monitor Server HTTP" -Direction Inbound -Action Allow -Protocol TCP -LocalPort $DeploymentConfig.ServerPort -RemoteAddress $remoteAddresses | Out-Null

$startScript = Join-Path $scriptsTarget "Start-Server.ps1"
$startArguments = "-NoProfile -ExecutionPolicy Bypass -File `"$startScript`" -InstallRoot `"$InstallRoot`""
$serverAction = New-ScheduledTaskAction -Execute "powershell.exe" -Argument $startArguments
$serverTrigger = New-ScheduledTaskTrigger -AtStartup
$serverPrincipal = New-ScheduledTaskPrincipal -UserId "SYSTEM" -LogonType ServiceAccount -RunLevel Highest
$serverSettings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 1)
Register-ScheduledTask -TaskName "PCMonitorServer" -Action $serverAction -Trigger $serverTrigger -Principal $serverPrincipal -Settings $serverSettings -Force | Out-Null

$backupScript = Join-Path $scriptsTarget "Backup-ServerData.ps1"
$backupArguments = "-NoProfile -ExecutionPolicy Bypass -File `"$backupScript`" -InstallRoot `"$InstallRoot`""
$backupAction = New-ScheduledTaskAction -Execute "powershell.exe" -Argument $backupArguments
$backupTrigger = New-ScheduledTaskTrigger -Daily -At "02:40"
Register-ScheduledTask -TaskName "PCMonitorBackup" -Action $backupAction -Trigger $backupTrigger -Principal $serverPrincipal -Settings $serverSettings -Force | Out-Null

Start-ScheduledTask -TaskName "PCMonitorServer"
$health = $null
$healthError = $null
$deadline = (Get-Date).AddSeconds(30)
while ((Get-Date) -lt $deadline -and $null -eq $health) {
    try {
        $health = Invoke-RestMethod "http://127.0.0.1:$($DeploymentConfig.ServerPort)/health" -ErrorAction Stop
    } catch {
        $healthError = $_.Exception.Message
        Start-Sleep -Seconds 1
    }
}
if ($null -eq $health -or $health.status -ne "ok") {
    $detail = if ($healthError) { " Last error: $healthError" } else { "" }
    throw "The server task started but the health check did not return ok. Check $logDirectory\server.log.$detail"
}
Write-Output "PC Monitor Server installed. Dashboard: http://$($DeploymentConfig.ServerAddress):$($DeploymentConfig.ServerPort)/"
