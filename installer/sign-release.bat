@echo off
setlocal

:: Requires an organization-issued code-signing certificate in the Windows
:: certificate store. This script deliberately does not handle private keys.
if "%SIGNTOOL_CERT_SHA1%"=="" (
    echo Set SIGNTOOL_CERT_SHA1 to the signing certificate thumbprint first.
    exit /b 1
)

signtool sign /sha1 %SIGNTOOL_CERT_SHA1% /fd SHA256 /tr http://timestamp.digicert.com /td SHA256 "%~dp0pc-monitor-agent.exe"
signtool verify /pa /v "%~dp0pc-monitor-agent.exe"
