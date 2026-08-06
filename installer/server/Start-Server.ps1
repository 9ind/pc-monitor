param(
    [string]$InstallRoot = "C:\ProgramData\PCMonitorServer"
)

$ErrorActionPreference = "Stop"
$configPath = Join-Path $InstallRoot "config\server.env"
$pythonPath = Join-Path $InstallRoot "runtime\Scripts\python.exe"
$appPath = Join-Path $InstallRoot "app\server"
$logPath = Join-Path $InstallRoot "logs\server.log"

if (!(Test-Path $configPath) -or !(Test-Path $pythonPath) -or !(Test-Path $appPath)) {
    throw "PC Monitor Server installation is incomplete."
}

Get-Content $configPath | ForEach-Object {
    if ($_ -match "^([^#=]+)=(.*)$") {
        Set-Item -Path "Env:$($matches[1].Trim())" -Value $matches[2].Trim()
    }
}

New-Item -ItemType Directory -Force -Path (Split-Path $logPath) | Out-Null
$serverArguments = @("-m", "uvicorn", "main:app", "--host", $env:PC_MONITOR_BIND_HOST, "--port", $env:PC_MONITOR_PORT)
if ($env:PC_MONITOR_TLS_CERT_FILE -or $env:PC_MONITOR_TLS_KEY_FILE) {
    if (!$env:PC_MONITOR_TLS_CERT_FILE -or !$env:PC_MONITOR_TLS_KEY_FILE) {
        throw "Both PC_MONITOR_TLS_CERT_FILE and PC_MONITOR_TLS_KEY_FILE are required for HTTPS."
    }
    $serverArguments += @("--ssl-certfile", $env:PC_MONITOR_TLS_CERT_FILE, "--ssl-keyfile", $env:PC_MONITOR_TLS_KEY_FILE)
}
Push-Location $appPath
try {
    $quotedArguments = $serverArguments | ForEach-Object { '"' + $_.Replace('"', '\"') + '"' }
    $serverCommand = '"{0}" {1} 1>> "{2}" 2>&1' -f $pythonPath, ($quotedArguments -join ' '), $logPath
    & $env:ComSpec /d /c $serverCommand
    $serverExitCode = $LASTEXITCODE
} finally {
    Pop-Location
}

if ($serverExitCode -ne 0) {
    throw "Uvicorn exited with code $serverExitCode. Check $logPath."
}
