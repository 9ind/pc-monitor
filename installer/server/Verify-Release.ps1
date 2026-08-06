param(
    [string]$ReleaseRoot = (Split-Path (Split-Path $PSScriptRoot -Parent) -Parent)
)

$ErrorActionPreference = "Stop"
$manifestPath = Join-Path $ReleaseRoot "SHA256SUMS.txt"
if (!(Test-Path $manifestPath)) {
    throw "SHA256SUMS.txt was not found in: $ReleaseRoot"
}

$failed = @()
Get-Content $manifestPath | ForEach-Object {
    if ($_ -match "^([0-9A-Fa-f]{64}) \*(.+)$") {
        $expected = $matches[1].ToUpperInvariant()
        $relativePath = $matches[2]
        $filePath = Join-Path $ReleaseRoot $relativePath.Replace("/", "\")
        if (!(Test-Path $filePath)) {
            $failed += "$relativePath (missing)"
            return
        }
        $actual = (Get-FileHash -Algorithm SHA256 -LiteralPath $filePath).Hash.ToUpperInvariant()
        if ($actual -ne $expected) {
            $failed += "$relativePath (hash mismatch)"
        }
    }
}

if ($failed.Count -gt 0) {
    throw "Release verification failed:`n$($failed -join "`n")"
}
Write-Output "Release verification passed."
