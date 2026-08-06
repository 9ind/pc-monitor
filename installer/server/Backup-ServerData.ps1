param(
    [string]$InstallRoot = "C:\ProgramData\PCMonitorServer"
)

$ErrorActionPreference = "Stop"
$configPath = Join-Path $InstallRoot "config\server.env"
$pythonPath = Join-Path $InstallRoot "runtime\Scripts\python.exe"
$appPath = Join-Path $InstallRoot "app\server"

if (!(Test-Path $configPath) -or !(Test-Path $pythonPath)) {
    throw "PC Monitor Server installation is incomplete."
}

$settings = @{}
Get-Content $configPath | ForEach-Object {
    if ($_ -match "^([^#=]+)=(.*)$") {
        $settings[$matches[1].Trim()] = $matches[2].Trim()
    }
}

$databasePath = $settings["PC_MONITOR_DB"]
$backupDirectory = $settings["PC_MONITOR_BACKUP_DIR"]
$retentionDays = [int]$settings["PC_MONITOR_BACKUP_RETENTION_DAYS"]
$timestamp = Get-Date -Format "yyyyMMdd-HHmmss"
$backupPath = Join-Path $backupDirectory "pc-monitor-$timestamp.db"

& $pythonPath (Join-Path $appPath "backup_database.py") --source $databasePath --destination $backupPath
if ($LASTEXITCODE -ne 0) {
    throw "Database backup failed."
}

Get-ChildItem -Path $backupDirectory -Filter "pc-monitor-*.db" -File |
    Where-Object { $_.LastWriteTime -lt (Get-Date).AddDays(-$retentionDays) } |
    Remove-Item -Force
Write-Output "Backup created: $backupPath"
