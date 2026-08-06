param(
    [Parameter(Mandatory = $true)]
    [string]$AgentPythonPath,
    [string]$OutputDirectory = (Join-Path $PSScriptRoot "..\release"),
    [string]$ReleaseVersion = "1.0.0"
)

$ErrorActionPreference = "Stop"
$repoRoot = Split-Path $PSScriptRoot -Parent
$builderPython = (Get-Command python -ErrorAction Stop).Source
$releaseRoot = [IO.Path]::GetFullPath((Join-Path $OutputDirectory "pc-monitor-offline-$ReleaseVersion"))
$workRoot = [IO.Path]::GetFullPath((Join-Path $OutputDirectory "build-work"))
$env:PYTHONUTF8 = "1"

function Add-BuildLog([string]$Message) {
    $line = "$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') $Message"
    Write-Host $line
    Add-Content -LiteralPath (Join-Path $releaseRoot "BUILD_LOG.txt") -Value $line -Encoding utf8
}

function Invoke-Python([string]$PythonPath, [string[]]$Arguments) {
    & $PythonPath @Arguments
    if ($LASTEXITCODE -ne 0) {
        throw "Python command failed: $PythonPath $($Arguments -join ' ')"
    }
}

function Copy-CleanDirectory([string]$Source, [string]$Destination) {
    if (Test-Path $Destination) {
        Remove-Item -LiteralPath $Destination -Recurse -Force
    }
    Copy-Item -LiteralPath $Source -Destination $Destination -Recurse -Force
    Get-ChildItem -Path $Destination -Recurse -Directory -Filter "__pycache__" -ErrorAction SilentlyContinue |
        Remove-Item -Recurse -Force
    Get-ChildItem -Path $Destination -Recurse -File -Include "*.db", "*.db-wal", "*.db-shm", "*.pyc" -ErrorAction SilentlyContinue |
        Remove-Item -Force
}

function Download-File([string]$Uri, [string]$Destination) {
    if (!(Test-Path $Destination)) {
        Add-BuildLog "Downloading $Uri"
        Invoke-WebRequest -Uri $Uri -OutFile $Destination
    }
}

if (Test-Path $releaseRoot) {
    throw "Release output already exists: $releaseRoot"
}
if (!(Test-Path $AgentPythonPath)) {
    throw "AgentPythonPath was not found: $AgentPythonPath"
}

Invoke-Python $builderPython @("-c", "import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)")
Invoke-Python $AgentPythonPath @("-c", "import sys; raise SystemExit(0 if sys.version_info[:2] == (3, 8) else 1)")

New-Item -ItemType Directory -Force -Path $releaseRoot, $workRoot | Out-Null
New-Item -ItemType Directory -Force -Path (Join-Path $releaseRoot "runtimes"), (Join-Path $releaseRoot "wheelhouse\server"), (Join-Path $releaseRoot "wheelhouse\agent-runtime"), (Join-Path $releaseRoot "wheelhouse\agent-build"), (Join-Path $releaseRoot "installer"), (Join-Path $releaseRoot "agent-installer") | Out-Null
Set-Content -LiteralPath (Join-Path $releaseRoot "BUILD_LOG.txt") -Value "PC Monitor offline release build" -Encoding utf8

try {
    Add-BuildLog "Copying application source and deployment scripts"
    Copy-CleanDirectory (Join-Path $repoRoot "server") (Join-Path $releaseRoot "server")
    Copy-CleanDirectory (Join-Path $repoRoot "agent") (Join-Path $releaseRoot "agent-source")
    Remove-Item -LiteralPath (Join-Path $releaseRoot "agent-source\config.yaml") -Force -ErrorAction SilentlyContinue
    Copy-Item -LiteralPath (Join-Path $repoRoot "installer\server") -Destination (Join-Path $releaseRoot "installer\server") -Recurse -Force
    Copy-Item -LiteralPath (Join-Path $repoRoot "installer\install.bat") -Destination (Join-Path $releaseRoot "agent-installer\install.bat") -Force
    Copy-Item -LiteralPath (Join-Path $repoRoot "installer\uninstall.bat") -Destination (Join-Path $releaseRoot "agent-installer\uninstall.bat") -Force
    Copy-Item -LiteralPath (Join-Path $repoRoot "installer\Register-AgentTask.ps1") -Destination (Join-Path $releaseRoot "agent-installer\Register-AgentTask.ps1") -Force
    Copy-Item -LiteralPath (Join-Path $repoRoot "installer\Unregister-AgentTask.ps1") -Destination (Join-Path $releaseRoot "agent-installer\Unregister-AgentTask.ps1") -Force
    Copy-Item -LiteralPath (Join-Path $repoRoot "installer\config.release.yaml") -Destination (Join-Path $releaseRoot "agent-installer\config.yaml") -Force
    Copy-Item -LiteralPath (Join-Path $repoRoot "DEPLOYMENT_GUIDE_CN.md") -Destination (Join-Path $releaseRoot "DEPLOYMENT_GUIDE_CN.md") -Force
    Copy-Item -LiteralPath (Join-Path $repoRoot "OPS_IP_ACCESS_AND_DATA_MAINTENANCE_CN.md") -Destination (Join-Path $releaseRoot "OPS_IP_ACCESS_AND_DATA_MAINTENANCE_CN.md") -Force
    Copy-Item -LiteralPath (Join-Path $repoRoot "OFFLINE_BUILD.md") -Destination (Join-Path $releaseRoot "OFFLINE_BUILD.md") -Force

    Download-File "https://www.python.org/ftp/python/3.10.11/python-3.10.11-amd64.exe" (Join-Path $releaseRoot "runtimes\python-3.10.11-amd64.exe")
    Download-File "https://www.python.org/ftp/python/3.8.10/python-3.8.10-amd64.exe" (Join-Path $releaseRoot "runtimes\python-3.8.10-amd64.exe")

    Add-BuildLog "Downloading Windows x64 server dependencies"
    Invoke-Python $builderPython @("-m", "pip", "download", "--disable-pip-version-check", "--only-binary=:all:", "--platform", "win_amd64", "--python-version", "310", "--implementation", "cp", "--abi", "cp310", "--dest", (Join-Path $releaseRoot "wheelhouse\server"), "-r", (Join-Path $repoRoot "server\requirements.lock"))

    Add-BuildLog "Downloading Windows x64 Agent build dependencies"
    Invoke-Python $builderPython @("-m", "pip", "download", "--disable-pip-version-check", "--only-binary=:all:", "--platform", "win_amd64", "--python-version", "38", "--implementation", "cp", "--abi", "cp38", "--dest", (Join-Path $releaseRoot "wheelhouse\agent-runtime"), "-r", (Join-Path $repoRoot "agent\requirements.lock"))
    Invoke-Python $builderPython @("-m", "pip", "download", "--disable-pip-version-check", "--only-binary=:all:", "--platform", "win_amd64", "--python-version", "38", "--implementation", "cp", "--abi", "cp38", "--dest", (Join-Path $releaseRoot "wheelhouse\agent-build"), "-r", (Join-Path $repoRoot "agent\build-requirements.lock"))

    Add-BuildLog "Building Windows 7-compatible Agent executable"
    $agentWork = Join-Path $workRoot "agent"
    Copy-CleanDirectory (Join-Path $repoRoot "agent") $agentWork
    Copy-Item -LiteralPath (Join-Path $repoRoot "agent\config.example.yaml") -Destination (Join-Path $agentWork "config.yaml") -Force
    $agentVenv = Join-Path $workRoot "agent-build-venv"
    Invoke-Python $AgentPythonPath @("-m", "venv", $agentVenv)
    $agentBuildPython = Join-Path $agentVenv "Scripts\python.exe"
    Invoke-Python $agentBuildPython @("-m", "pip", "install", "--no-index", "--find-links", (Join-Path $releaseRoot "wheelhouse\agent-runtime"), "--find-links", (Join-Path $releaseRoot "wheelhouse\agent-build"), "-r", (Join-Path $repoRoot "agent\requirements.lock"), "-r", (Join-Path $repoRoot "agent\build-requirements.lock"))
    Push-Location $agentWork
    try {
        Invoke-Python $agentBuildPython @("-m", "PyInstaller", "--noconfirm", "--clean", "build.spec")
    } finally {
        Pop-Location
    }
    $agentExecutable = Join-Path $agentWork "dist\pc-monitor-agent.exe"
    if (!(Test-Path $agentExecutable)) {
        throw "Agent build did not produce pc-monitor-agent.exe."
    }
    Copy-Item -LiteralPath $agentExecutable -Destination (Join-Path $releaseRoot "agent-installer\pc-monitor-agent.exe") -Force

    $launcherWork = Join-Path $workRoot "agent-launchers"
    $installerLauncherWork = Join-Path $launcherWork "installer"
    $uninstallerLauncherWork = Join-Path $launcherWork "uninstaller"
    New-Item -ItemType Directory -Force -Path (Join-Path $installerLauncherWork "payload"), (Join-Path $uninstallerLauncherWork "payload") | Out-Null
    Copy-Item -LiteralPath (Join-Path $repoRoot "installer\agent_installer_launcher.py") -Destination (Join-Path $installerLauncherWork "agent_installer_launcher.py") -Force
    Copy-Item -LiteralPath (Join-Path $repoRoot "installer\agent_uninstaller_launcher.py") -Destination (Join-Path $uninstallerLauncherWork "agent_uninstaller_launcher.py") -Force
    Copy-Item -LiteralPath $agentExecutable -Destination (Join-Path $installerLauncherWork "payload\pc-monitor-agent.exe") -Force
    Copy-Item -LiteralPath (Join-Path $repoRoot "installer\Register-AgentTask.ps1") -Destination (Join-Path $installerLauncherWork "payload\Register-AgentTask.ps1") -Force
    Copy-Item -LiteralPath (Join-Path $repoRoot "installer\Unregister-AgentTask.ps1") -Destination (Join-Path $installerLauncherWork "payload\Unregister-AgentTask.ps1") -Force
    Copy-Item -LiteralPath (Join-Path $repoRoot "installer\Unregister-AgentTask.ps1") -Destination (Join-Path $uninstallerLauncherWork "payload\Unregister-AgentTask.ps1") -Force

    Push-Location $installerLauncherWork
    try {
        Invoke-Python $agentBuildPython @("-m", "PyInstaller", "--noconfirm", "--clean", "--onefile", "--windowed", "--uac-admin", "--name", "PCMonitorAgentInstaller", "--add-data", "payload;payload", "agent_installer_launcher.py")
    } finally {
        Pop-Location
    }
    Push-Location $uninstallerLauncherWork
    try {
        Invoke-Python $agentBuildPython @("-m", "PyInstaller", "--noconfirm", "--clean", "--onefile", "--windowed", "--uac-admin", "--name", "PCMonitorAgentUninstaller", "--add-data", "payload;payload", "agent_uninstaller_launcher.py")
    } finally {
        Pop-Location
    }
    $installerExecutable = Join-Path $installerLauncherWork "dist\PCMonitorAgentInstaller.exe"
    $uninstallerExecutable = Join-Path $uninstallerLauncherWork "dist\PCMonitorAgentUninstaller.exe"
    if (!(Test-Path $installerExecutable) -or !(Test-Path $uninstallerExecutable)) {
        throw "Agent installer executable build did not complete."
    }
    Copy-Item -LiteralPath $installerExecutable -Destination (Join-Path $releaseRoot "agent-installer\PCMonitorAgentInstaller.exe") -Force
    Copy-Item -LiteralPath $uninstallerExecutable -Destination (Join-Path $releaseRoot "agent-installer\PCMonitorAgentUninstaller.exe") -Force

    $directRequirements = @()
    Get-Content (Join-Path $repoRoot "server\requirements.lock"), (Join-Path $repoRoot "agent\requirements.lock"), (Join-Path $repoRoot "agent\build-requirements.lock") | ForEach-Object {
        if ($_ -match "^([A-Za-z0-9_.\[\]-]+)==([^\s#]+)") {
            $directRequirements += [PSCustomObject]@{ name = $matches[1]; version = $matches[2] }
        }
    }
    $commit = (git -C $repoRoot rev-parse HEAD 2>$null)
    [PSCustomObject]@{
        format = "CycloneDX-like inventory"
        generated_at_utc = (Get-Date).ToUniversalTime().ToString("o")
        python = @(
            @{ name = "Python"; version = "3.10.11"; usage = "server" },
            @{ name = "Python"; version = "3.8.10"; usage = "agent-builder" }
        )
        direct_dependencies = $directRequirements
    } | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath (Join-Path $releaseRoot "SBOM.json") -Encoding utf8
    [PSCustomObject]@{
        version = $ReleaseVersion
        generated_at_utc = (Get-Date).ToUniversalTime().ToString("o")
        source_commit = $commit
        transport = "HTTP trial only"
        server_runtime = "Python 3.10.11 x64"
        agent_builder_runtime = "Python 3.8.10 x64"
    } | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $releaseRoot "RELEASE_MANIFEST.json") -Encoding utf8
    Add-BuildLog "Generating SHA-256 manifest and completing release"
    Get-ChildItem -Path $releaseRoot -File -Recurse |
        Where-Object { $_.Name -ne "SHA256SUMS.txt" } |
        Sort-Object FullName |
        ForEach-Object {
            $hash = (Get-FileHash -Algorithm SHA256 -LiteralPath $_.FullName).Hash.ToUpperInvariant()
            $relative = $_.FullName.Substring($releaseRoot.Length + 1).Replace("\\", "/")
            "$hash *$relative"
        } | Set-Content -LiteralPath (Join-Path $releaseRoot "SHA256SUMS.txt") -Encoding ascii
    Write-Host "Release build completed: $releaseRoot"
} catch {
    Add-BuildLog "FAILED: $($_.Exception.Message)"
    throw
}
