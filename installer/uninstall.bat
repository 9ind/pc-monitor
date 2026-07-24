@echo off
setlocal

:: PC Monitor Agent 卸载脚本
:: 需要以管理员身份运行

set SERVICE_NAME=PCMonitorAgent
set INSTALL_DIR=%~dp0

echo ========================================
echo   PC Monitor Agent 卸载
echo ========================================

net session >nul 2>&1
if %errorlevel% neq 0 (
    echo [错误] 请以管理员身份运行此脚本
    pause
    exit /b 1
)

sc query %SERVICE_NAME% >nul 2>&1
if %errorlevel% neq 0 (
    echo 服务未安装，无需卸载
    pause
    exit /b 0
)

echo 停止服务...
sc stop %SERVICE_NAME%
timeout /t 3 /nobreak >nul

echo 删除服务...
if exist "%INSTALL_DIR%pc-monitor-service.exe" (
    "%INSTALL_DIR%pc-monitor-service.exe" remove
) else (
    sc delete %SERVICE_NAME%
)

echo.
echo [成功] PC Monitor Agent 已卸载
pause
