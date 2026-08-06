param(
    [Parameter(Mandatory = $true)]
    [string]$AgentPath,
    [Parameter(Mandatory = $true)]
    [string]$ConfigPath,
    [string]$TaskName = "PCMonitorAgent"
)

$ErrorActionPreference = "Stop"

if (!(Test-Path -LiteralPath $AgentPath)) {
    throw "Agent executable was not found: $AgentPath"
}
if (!(Test-Path -LiteralPath $ConfigPath)) {
    throw "Agent configuration was not found: $ConfigPath"
}

function Escape-XmlValue([string]$Value) {
    return [Security.SecurityElement]::Escape($Value)
}

function Invoke-SchTasksSilently([string]$Arguments) {
    & $env:ComSpec /d /c ("schtasks.exe " + $Arguments + " >nul 2>&1")
    return $LASTEXITCODE
}

$user = [Security.Principal.WindowsIdentity]::GetCurrent().Name
$quote = [char]34
$arguments = "--config $quote$ConfigPath$quote"
$xmlPath = Join-Path $env:TEMP ("PCMonitorAgent-" + [Guid]::NewGuid().ToString() + ".xml")
$taskXml = @"
<?xml version="1.0" encoding="UTF-16"?>
<Task version="1.2" xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">
  <RegistrationInfo>
    <Author>$(Escape-XmlValue $user)</Author>
    <Description>PC Monitor Agent for the current user</Description>
  </RegistrationInfo>
  <Triggers>
    <LogonTrigger>
      <Enabled>true</Enabled>
      <UserId>$(Escape-XmlValue $user)</UserId>
    </LogonTrigger>
  </Triggers>
  <Principals>
    <Principal id="AgentPrincipal">
      <UserId>$(Escape-XmlValue $user)</UserId>
      <LogonType>InteractiveToken</LogonType>
      <RunLevel>LeastPrivilege</RunLevel>
    </Principal>
  </Principals>
  <Settings>
    <MultipleInstancesPolicy>IgnoreNew</MultipleInstancesPolicy>
    <DisallowStartIfOnBatteries>false</DisallowStartIfOnBatteries>
    <StopIfGoingOnBatteries>false</StopIfGoingOnBatteries>
    <AllowHardTerminate>true</AllowHardTerminate>
    <StartWhenAvailable>true</StartWhenAvailable>
    <RunOnlyIfNetworkAvailable>false</RunOnlyIfNetworkAvailable>
    <AllowStartOnDemand>true</AllowStartOnDemand>
    <Enabled>true</Enabled>
    <Hidden>false</Hidden>
    <RunOnlyIfIdle>false</RunOnlyIfIdle>
    <WakeToRun>false</WakeToRun>
    <ExecutionTimeLimit>PT0S</ExecutionTimeLimit>
    <Priority>7</Priority>
    <RestartOnFailure>
      <Interval>PT1M</Interval>
      <Count>255</Count>
    </RestartOnFailure>
  </Settings>
  <Actions Context="AgentPrincipal">
    <Exec>
      <Command>$(Escape-XmlValue $AgentPath)</Command>
      <Arguments>$(Escape-XmlValue $arguments)</Arguments>
    </Exec>
  </Actions>
</Task>
"@

try {
    [IO.File]::WriteAllText($xmlPath, $taskXml, [Text.Encoding]::Unicode)
    if ((Invoke-SchTasksSilently ('/Query /TN "' + $taskName + '"')) -eq 0) {
        [void](Invoke-SchTasksSilently ('/End /TN "' + $taskName + '"'))
        [void](Invoke-SchTasksSilently ('/Delete /TN "' + $taskName + '" /F'))
    }
    & schtasks.exe /Create /TN $taskName /XML $xmlPath /F
    if ($LASTEXITCODE -ne 0) {
        throw "Failed to create the Agent task."
    }

    & schtasks.exe /Run /TN $taskName
    if ($LASTEXITCODE -ne 0) {
        throw "Failed to start the Agent task."
    }

    Start-Sleep -Seconds 5
    $agentProcesses = @(
        Get-WmiObject Win32_Process -Filter "Name='pc-monitor-agent.exe'" -ErrorAction Stop |
            Where-Object { $_.ExecutablePath -eq $AgentPath }
    )
    if ($agentProcesses.Count -eq 0) {
        throw "The Agent process was not started. Check agent.log."
    }
} finally {
    if (Test-Path -LiteralPath $xmlPath) {
        Remove-Item -LiteralPath $xmlPath -Force
    }
}
