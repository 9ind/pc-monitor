param(
    [Parameter(Mandatory = $true)]
    [string]$AgentPath,
    [string]$TaskName = "PCMonitorAgent"
)

$ErrorActionPreference = "Stop"

function Invoke-SchTasksSilently([string]$Arguments) {
    & $env:ComSpec /d /c ("schtasks.exe " + $Arguments + " >nul 2>&1")
    return $LASTEXITCODE
}

if ((Invoke-SchTasksSilently ('/Query /TN "' + $taskName + '"')) -eq 0) {
    [void](Invoke-SchTasksSilently ('/End /TN "' + $taskName + '"'))
    & schtasks.exe /Delete /TN $taskName /F
    if ($LASTEXITCODE -ne 0) {
        throw "Failed to remove the Agent task."
    }
}

$agentProcesses = @(
    Get-WmiObject Win32_Process -Filter "Name='pc-monitor-agent.exe'" -ErrorAction SilentlyContinue |
        Where-Object { $_.ExecutablePath -eq $AgentPath }
)
foreach ($agentProcess in $agentProcesses) {
    Stop-Process -Id $agentProcess.ProcessId -Force -ErrorAction Stop
}
if ($agentProcesses.Count -gt 0) {
    Start-Sleep -Seconds 2
}
