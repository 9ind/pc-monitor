@echo off
setlocal

:: PC Monitor Agent 安装脚本
:: 需要以管理员身份运行

set SERVICE_NAME=PCMonitorAgent
set INSTALL_DIR=%~dp0

echo ========================================
echo   PC Monitor Agent 安装
echo ========================================

:: 检查管理员权限
net session >nul 2>&1
if %errorlevel% neq 0 (
    echo [错误] 请以管理员身份运行此脚本
    pause
    exit /b 1
)

:: 检查文件
if not exist "%INSTALL_DIR%pc-monitor-service.exe" (
    echo [错误] 找不到 pc-monitor-service.exe
    echo 请先将打包好的 exe 文件放到 installer 目录
    pause
    exit /b 1
)

if not exist "%INSTALL_DIR%config.yaml" (
    echo [错误] 找不到 config.yaml，请先配置服务器地址
    pause
    exit /b 1
)

:: 停止并删除旧服务
sc query %SERVICE_NAME% >nul 2>&1
if %errorlevel% equ 0 (
    echo 停止旧服务...
    sc stop %SERVICE_NAME%
    timeout /t 3 /nobreak >nul
    sc delete %SERVICE_NAME%
    timeout /t 2 /nobreak >nul
)

:: 安装服务
echo 安装 Windows 服务...
"%INSTALL_DIR%pc-monitor-service.exe" install

if %errorlevel% neq 0 (
    echo [错误] 服务安装失败
    pause
    exit /b 1
)

:: 启动服务
echo 启动服务...
sc start %SERVICE_NAME%

if %errorlevel% neq 0 (
    echo [警告] 服务启动失败，请检查 config.yaml 中的 server_url
    pause
    exit /b 1
)

echo.
echo [成功] PC Monitor Agent 已安装并启动
echo 服务名称: %SERVICE_NAME%
echo 安装目录: %INSTALL_DIR%
echo.
pause
