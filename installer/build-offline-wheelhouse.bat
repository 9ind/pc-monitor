@echo off
setlocal

:: Run on a controlled build machine with internet access, then transfer the
:: wheelhouse and SHA-256 manifest into the isolated network.
set OUTPUT_DIR=%~dp0offline-wheelhouse
if not exist "%OUTPUT_DIR%" mkdir "%OUTPUT_DIR%"

python -m pip download -r "%~dp0..\agent\requirements.lock" --dest "%OUTPUT_DIR%\agent"
python -m pip download -r "%~dp0..\server\requirements.lock" --dest "%OUTPUT_DIR%\server"

for /r "%OUTPUT_DIR%" %%F in (*.whl) do certutil -hashfile "%%F" SHA256 >> "%OUTPUT_DIR%\SHA256SUMS.txt"
echo Offline wheelhouse and SHA256SUMS.txt created in %OUTPUT_DIR%
