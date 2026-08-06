param(
    [switch]$RemoveData,
    [string]$InstallRoot = "C:\ProgramData\PCMonitorServer"
)

$ErrorActionPreference = "Stop"
$resolvedRoot = [IO.Path]::GetFullPath($InstallRoot).TrimEnd("\\")
if ($resolvedRoot -eq [IO.Path]::GetPathRoot($resolvedRoot).TrimEnd("\\") -or (Split-Path -Path $resolvedRoot -Leaf) -ne "PCMonitorServer") {
    throw "InstallRoot must be a dedicated PCMonitorServer directory."
}

function Stop-AndRemoveTask([string]$TaskName) {
    $task = Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue
    if ($null -eq $task) {
        return
    }
    if ($task.State -eq "Running") {
        Stop-ScheduledTask -TaskName $TaskName -ErrorAction Stop
        $deadline = (Get-Date).AddSeconds(30)
        while ((Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue).State -eq "Running" -and (Get-Date) -lt $deadline) {
            Start-Sleep -Seconds 1
        }
        if ((Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue).State -eq "Running") {
            throw "$TaskName did not stop within 30 seconds."
        }
    }
    Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false -ErrorAction Stop
}

Stop-AndRemoveTask "PCMonitorServer"
Stop-AndRemoveTask "PCMonitorBackup"
Get-NetFirewallRule -DisplayName "PC Monitor Server HTTP" -ErrorAction SilentlyContinue | Remove-NetFirewallRule

if ($RemoveData) {
    $runtimeInstaller = Join-Path $InstallRoot "scripts\python-3.10.11-amd64.exe"
    if (Test-Path $runtimeInstaller) {
        $runtimeUninstallProcess = Start-Process -FilePath $runtimeInstaller -ArgumentList @("/quiet", "/uninstall") -Wait -PassThru
        if ($runtimeUninstallProcess.ExitCode -ne 0) {
            throw "Managed Python runtime uninstall failed with exit code $($runtimeUninstallProcess.ExitCode)."
        }
    }
    $deadline = (Get-Date).AddSeconds(30)
    while ((Test-Path $InstallRoot) -and (Get-Date) -lt $deadline) {
        try {
            Remove-Item -LiteralPath $InstallRoot -Recurse -Force -ErrorAction Stop
        } catch {
            Start-Sleep -Seconds 1
        }
    }
    if (Test-Path $InstallRoot) {
        throw "Server files could not be removed from $InstallRoot."
    }
    Write-Output "Server program and monitoring data were removed."
} else {
    Write-Output "Server tasks and firewall rule were removed. Monitoring data remains in $InstallRoot."
}
