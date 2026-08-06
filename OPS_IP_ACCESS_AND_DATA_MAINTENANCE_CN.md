# PC Monitor：IP 白名单与监测数据运维手册

本文适用于已经完成服务端安装的 PC Monitor 离线发布包。所有命令均须在**服务端**以“管理员身份运行”的 PowerShell 中执行。

## 1. 先了解两类 IP

| 目的 | 服务端配置项 | 可填写格式 |
| --- | --- | --- |
| 允许客户端上报监测数据 | `PC_MONITOR_AGENT_NETWORKS` | 单个 IP 写为 `/32`，或填写网段 CIDR |
| 允许电脑打开仪表盘 | `PC_MONITOR_DASHBOARD_ALLOWED_IPS` | 仅限单个 IP |

示例：

```ini
PC_MONITOR_AGENT_NETWORKS=10.142.88.101/32,10.142.88.102/32,10.142.89.0/24
PC_MONITOR_DASHBOARD_ALLOWED_IPS=10.142.88.20,10.142.88.21,10.142.88.84
```

- `10.142.88.101/32`：只允许这一台客户端上报。
- `10.142.89.0/24`：允许 `10.142.89.1` 至 `10.142.89.254` 网段的客户端上报。
- 仪表盘白名单不能填写 `10.142.89.0/24` 等网段；必须逐台填写实际打开浏览器的电脑 IP。
- 必须保留服务器自身固定 IP。例如服务器 IP 是 `10.142.88.84`，则它也应保留在仪表盘白名单中。
- 不要填写 `0.0.0.0/0`，否则访问控制将失去意义。

## 2. 新增或修改 IP 白名单

### 步骤 1：备份当前数据

```powershell
C:\ProgramData\PCMonitorServer\scripts\Backup-ServerData.ps1
```

记录命令输出的备份文件路径，确认显示 `Backup created:`。

### 步骤 2：编辑服务端实际生效的配置

> 已安装后的实际配置文件是 `C:\ProgramData\PCMonitorServer\config\server.env`。发布包内的 `deployment-config.ps1` 仅用于首次安装，安装完成后单独修改它不会生效。

```powershell
notepad C:\ProgramData\PCMonitorServer\config\server.env
```

修改下列两行，多个值使用英文逗号分隔：

```ini
PC_MONITOR_AGENT_NETWORKS=10.142.88.101/32,10.142.88.102/32,10.142.89.0/24
PC_MONITOR_DASHBOARD_ALLOWED_IPS=10.142.88.20,10.142.88.21,10.142.88.84
```

保存后关闭记事本。请先确认当前管理电脑的 IP 和服务器 IP 都仍在仪表盘白名单中，再继续下一步。

### 步骤 3：同步更新 Windows 防火墙

将以下地址替换为步骤 2 中的**完整**列表。监测端单机 IP 保留 `/32`；仪表盘 IP 和服务器 IP 不需要 `/32`。

```powershell
$remoteAddresses = @(
    '10.142.88.101/32',
    '10.142.88.102/32',
    '10.142.89.0/24',
    '10.142.88.20',
    '10.142.88.21',
    '10.142.88.84'
)

Get-NetFirewallRule -DisplayName 'PC Monitor Server HTTP' -ErrorAction SilentlyContinue |
    Remove-NetFirewallRule

New-NetFirewallRule `
    -DisplayName 'PC Monitor Server HTTP' `
    -Direction Inbound `
    -Action Allow `
    -Protocol TCP `
    -LocalPort 8080 `
    -RemoteAddress $remoteAddresses
```

### 步骤 4：重启服务端并验证

```powershell
Stop-ScheduledTask -TaskName PCMonitorServer
$deadline = (Get-Date).AddSeconds(30)
while ((Get-ScheduledTask -TaskName PCMonitorServer).State -eq 'Running' -and (Get-Date) -lt $deadline) {
    Start-Sleep -Seconds 1
}
if ((Get-ScheduledTask -TaskName PCMonitorServer).State -eq 'Running') {
    throw 'PCMonitorServer did not stop within 30 seconds.'
}

Start-ScheduledTask -TaskName PCMonitorServer
Start-Sleep -Seconds 5
Invoke-RestMethod http://127.0.0.1:8080/health
```

预期返回中包含：

```text
status : ok
```

可额外检查防火墙白名单：

```powershell
Get-NetFirewallRule -DisplayName 'PC Monitor Server HTTP' |
    Get-NetFirewallAddressFilter |
    Select-Object -ExpandProperty RemoteAddress
```

## 3. 修改白名单后是否需要重启客户端

**不需要。** 只要客户端的 `config.yaml` 中服务端地址、端口和密钥没有变化，重启服务端后客户端会在下一次心跳时自动上报，通常不超过 60 秒。

只有在修改了某台客户端自身的 `config.yaml`（例如服务端地址、端口、密钥或证书）时，才需要在该客户端执行：

```powershell
Stop-ScheduledTask -TaskName PCMonitorAgent
Start-ScheduledTask -TaskName PCMonitorAgent
```

## 4. 删除一个 IP 的访问权限

### 删除监测客户端 IP 或网段

1. 从 `PC_MONITOR_AGENT_NETWORKS` 中删除对应的 `IP/32` 或网段。
2. 从防火墙 `$remoteAddresses` 列表中删除同一项。
3. 按“步骤 4：重启服务端并验证”重启服务端。

结果：该来源的客户端无法继续上报，仪表盘会在离线判定时间后显示离线。**历史数据不会删除。**

### 删除仪表盘访问 IP

1. 从 `PC_MONITOR_DASHBOARD_ALLOWED_IPS` 中删除该 IP。
2. 从防火墙 `$remoteAddresses` 列表中删除同一项。
3. 重启服务端。

结果：该电脑不能再打开仪表盘；不会影响任何客户端的监测或历史数据。

## 5. 删除某台电脑及其全部历史数据

系统以**电脑名称（仪表盘中显示的 hostname）**保存监测记录，而不是按来源 IP 保存。因此“删除 IP”只会取消访问权限；如需同时删除数据，必须按电脑名称删除。

### 前置条件

1. 先卸载、停止目标电脑的客户端，或先从 `PC_MONITOR_AGENT_NETWORKS` 删除它的来源 IP 并重启服务端。
2. 确认该电脑不会再以相同名称上报；否则它会在下一次心跳后自动重新出现。
3. 从仪表盘准确复制目标电脑名称。

### 删除操作

将 `$hostName` 修改为仪表盘中显示的电脑名称。该操作会删除该电脑的心跳、状态事件、小时统计和电脑记录；开始前会创建数据库备份。

```powershell
$root = 'C:\ProgramData\PCMonitorServer'
$hostName = '填写仪表盘显示的电脑名称'

& "$root\scripts\Backup-ServerData.ps1"

Stop-ScheduledTask -TaskName PCMonitorServer
$deadline = (Get-Date).AddSeconds(30)
while ((Get-ScheduledTask -TaskName PCMonitorServer).State -eq 'Running' -and (Get-Date) -lt $deadline) {
    Start-Sleep -Seconds 1
}
if ((Get-ScheduledTask -TaskName PCMonitorServer).State -eq 'Running') {
    throw 'PCMonitorServer did not stop within 30 seconds.'
}

$settings = @{}
Get-Content "$root\config\server.env" | ForEach-Object {
    if ($_ -match '^([^#=]+)=(.*)$') {
        $settings[$matches[1].Trim()] = $matches[2].Trim()
    }
}

$cleanup = @'
import sqlite3
import sys

database_path, hostname = sys.argv[1:]
connection = sqlite3.connect(database_path)
try:
    with connection:
        for table in ("heartbeat_samples", "status_events", "hourly_stats", "machines"):
            result = connection.execute(
                f"DELETE FROM {table} WHERE hostname = ?",
                (hostname,),
            )
            print(f"{table}: {result.rowcount}")
finally:
    connection.close()
'@

& "$root\runtime\Scripts\python.exe" -c $cleanup $settings['PC_MONITOR_DB'] $hostName
if ($LASTEXITCODE -ne 0) {
    throw 'Machine data cleanup failed.'
}

Start-ScheduledTask -TaskName PCMonitorServer
Start-Sleep -Seconds 5
Invoke-RestMethod http://127.0.0.1:8080/health
```

输出会显示每张表实际删除的行数。健康检查返回 `status : ok` 后，刷新仪表盘确认目标电脑已消失。

如误删，可使用备份恢复：

```powershell
C:\ProgramData\PCMonitorServer\scripts\Restore-ServerData.ps1 `
    -BackupFile 'C:\ProgramData\PCMonitorServer\backups\pc-monitor-<时间>.db' `
    -ConfirmRestore
```
