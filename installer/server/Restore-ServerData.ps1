param(
    [Parameter(Mandatory = $true)]
    [string]$BackupFile,
    [switch]$ConfirmRestore,
    [string]$InstallRoot = "C:\ProgramData\PCMonitorServer"
)

$ErrorActionPreference = "Stop"
if (!$ConfirmRestore) {
    throw "Add -ConfirmRestore after verifying the selected backup file."
}
if (!(Test-Path $BackupFile)) {
    throw "Backup file was not found: $BackupFile"
}

$configPath = Join-Path $InstallRoot "config\server.env"
$settings = @{}
Get-Content $configPath | ForEach-Object {
    if ($_ -match "^([^#=]+)=(.*)$") {
        $settings[$matches[1].Trim()] = $matches[2].Trim()
    }
}

$databasePath = $settings["PC_MONITOR_DB"]
$taskName = "PCMonitorServer"
& (Join-Path $PSScriptRoot "Backup-ServerData.ps1") -InstallRoot $InstallRoot
Stop-ScheduledTask -TaskName $taskName -ErrorAction SilentlyContinue
$deadline = (Get-Date).AddSeconds(30)
while ((Get-ScheduledTask -TaskName $taskName -ErrorAction SilentlyContinue).State -eq "Running" -and (Get-Date) -lt $deadline) {
    Start-Sleep -Seconds 1
}
if ((Get-ScheduledTask -TaskName $taskName -ErrorAction SilentlyContinue).State -eq "Running") {
    throw "The server task did not stop within 30 seconds. Restore was not started."
}

try {
    Remove-Item -LiteralPath $databasePath -Force -ErrorAction SilentlyContinue
    Remove-Item -LiteralPath "$databasePath-wal" -Force -ErrorAction SilentlyContinue
    Remove-Item -LiteralPath "$databasePath-shm" -Force -ErrorAction SilentlyContinue
    Copy-Item -LiteralPath $BackupFile -Destination $databasePath -Force
} finally {
    Start-ScheduledTask -TaskName $taskName
}
Write-Output "Restore completed from: $BackupFile"
