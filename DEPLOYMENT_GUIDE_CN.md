# PC Monitor 隔离内网离线部署教程

本教程适用于 **Windows 64 位服务器**、**Win7/10/11 64 位客户端** 和没有外网访问能力的隔离试点网络。

> **安全限制：本教程第一阶段使用 HTTP。** HTTP 可被同网段设备窃听或篡改，且当前 Agent 没有设备级身份认证。只能在隔离试点网使用，不能直接用于正式生产内网、考勤或安全审计。试点验收通过后，必须按本文最后的 HTTPS 章节升级。

## 0. 开始前准备

准备三类设备：

| 设备 | 需要的条件 |
| --- | --- |
| 联网构建机 | Windows 64 位、可访问 python.org 与 PyPI、可安装 Python |
| 内网服务器 | Windows 64 位、本地管理员权限、固定 IP 或 DHCP 保留地址 |
| 被监测客户端 | Win7/10/11 64 位、目标用户可登录桌面 |

在开始前填写下表。尖括号不是实际内容，部署时必须替换。

| 参数 | 示例 | 你的值 |
| --- | --- | --- |
| 服务器固定 IP | `192.168.10.10` | |
| Agent 网段 | `192.168.10.0/24` | |
| 管理员电脑 IP | `192.168.10.20` | |
| 服务端端口 | `8080` | |
| 数据目录 | `C:\ProgramData\PCMonitorServer\data` | |
| 备份目录 | `C:\ProgramData\PCMonitorServer\backups` | |

管理员 IP 必须是实际打开仪表盘的电脑地址。服务器自己的固定 IP 会被安装脚本自动加入查看白名单。

## 1. 在联网构建机制作离线发布包

1. 获取本项目完整源码，并在项目根目录打开 PowerShell。
2. 安装 Python 3.10 64 位，用于下载服务器依赖；安装 Python 3.8.10 64 位，用于构建兼容 Win7 的 Agent。构建机本身不需要是 Win7。
3. 找到 Python 3.8 的 `python.exe`。常见位置为：

   ```powershell
   C:\Users\<你的用户名>\AppData\Local\Programs\Python\Python38\python.exe
   ```

4. 执行以下命令。此步骤会下载官方 Python 安装包、锁定依赖、构建 Agent、生成 SBOM 和 SHA-256 清单；请保持联网直到完成。

   ```powershell
   Set-ExecutionPolicy -Scope Process Bypass
   .\installer\Build-OfflineRelease.ps1 `
     -AgentPythonPath "C:\Users\<你的用户名>\AppData\Local\Programs\Python\Python38\python.exe" `
     -ReleaseVersion "1.0.4"
   ```

5. 发布包位于 `release\pc-monitor-offline-1.0.4`。先校验它：

   ```powershell
   cd .\release\pc-monitor-offline-1.0.4
   .\installer\server\Verify-Release.ps1
   ```

   显示 `Release verification passed.` 才能继续。不要修改发布目录中的文件，否则必须重新生成校验清单。

6. 将整个 `pc-monitor-offline-1.0.4` 文件夹复制到 U 盘或经批准的内网文件共享中。不要只复制某几个 `.exe` 或 wheel 文件。

发布包包含：

- `runtimes`：Python 3.10.11 服务端运行时和 Python 3.8.10 Agent 构建运行时；
- `wheelhouse`：服务器、Agent 和 Agent 构建所需的离线 wheel；
- `server`：中心服务器源代码；
- `agent-installer`：已构建 Agent、配置模板、安装/卸载脚本，以及单文件安装/卸载 EXE；
- `installer\server`：服务端安装、启动、备份、恢复、卸载和校验脚本；
- `SHA256SUMS.txt`、`SBOM.json`、`RELEASE_MANIFEST.json`、`BUILD_LOG.txt`：交付核验材料。

## 2. 在隔离网络中安装服务器

1. 将发布包复制到服务器本地磁盘，例如 `D:\install\pc-monitor-offline-1.0.0`。
2. 在 PowerShell 中再次验证文件：

   ```powershell
   cd D:\install\pc-monitor-offline-1.0.0
   .\installer\server\Verify-Release.ps1
   ```

3. 创建部署参数文件：

   ```powershell
   cd .\installer\server
   Copy-Item .\deployment-config.example.ps1 .\deployment-config.ps1
   notepad .\deployment-config.ps1
   ```

4. 将文件中的所有尖括号内容替换为你的参数。例如：

   ```powershell
   $DeploymentConfig = @{
       ServerAddress = "192.168.10.10"
       ServerPort = 8080
       AgentNetworks = @("192.168.10.0/24")
       DashboardAllowedIPs = @("192.168.10.20")
       DataDirectory = "C:\ProgramData\PCMonitorServer\data"
       BackupDirectory = "C:\ProgramData\PCMonitorServer\backups"
       BackupRetentionDays = 14
   }
   ```

   `AgentNetworks` 是允许向 `/api/heartbeat` 发送心跳的网段；`DashboardAllowedIPs` 只能填写需要查看仪表盘的管理员电脑 IP。不要填写 `0.0.0.0/0`。

5. 用“以管理员身份运行”的 PowerShell 执行安装：

   ```powershell
   Set-ExecutionPolicy -Scope Process Bypass
    .\Install-Server.ps1
    ```

    脚本会拒绝空白/占位配置，创建 `C:\ProgramData\PCMonitorServer`，离线安装 Python 和依赖，创建 `PCMonitorServer` 与 `PCMonitorBackup` 计划任务，并创建仅允许试点网段访问 `8080` 的防火墙规则。首次安装会解压 Python 并安装离线依赖，通常需要 1 至 2 分钟；在显示成功或报错前不要关闭窗口。

6. 验证服务端：

   ```powershell
   Invoke-RestMethod http://127.0.0.1:8080/health
   Get-ScheduledTask -TaskName PCMonitorServer,PCMonitorBackup
   Get-Content C:\ProgramData\PCMonitorServer\logs\server.log -Tail 30
   ```

    健康检查应返回 `status : ok`。在管理员电脑浏览器打开 `http://<服务器IP>:8080/`。

### 2.1 服务端安装与访问排障

先确认以下前置条件，再重复执行安装：

1. **先校验、后配置。** 在服务器上的完整发布包中先运行 `Verify-Release.ps1`。校验通过后，才可按第 3 步从 `deployment-config.example.ps1` 创建 `deployment-config.ps1`。不要修改已校验发布包中的其他文件。
2. **客户端安装方式。** 单文件 `PCMonitorAgentInstaller.exe` 已固定服务器地址为 `http://10.142.88.84:8080`，不需要编辑配置文件。仅在使用备用 `install.bat` 时，才可在复制到客户端后的 `agent-installer\config.yaml` 中填写服务器 IP；不要修改服务器保存的完整发布包中的配置文件，否则完整性校验会报哈希不匹配。
3. **8080 端口必须空闲。** 安装前执行：

   ```powershell
   netstat -ano | findstr LISTENING | findstr :8080
   ```

   有输出表示端口已被占用。先确认并停止冲突程序，或为本次部署重新规划端口后再修改 `deployment-config.ps1`。
4. **必须提升权限。** `Install-Server.ps1`、备份、恢复和服务端卸载都必须在“以管理员身份运行”的 PowerShell 中执行；普通 PowerShell 会被脚本拒绝。

常见现象与处理方式：

| 现象 | 处理方式 |
| --- | --- |
| 提示 `An existing PC Monitor Server installation was found` | 当前版本不支持覆盖安装。先执行一次备份并将 `.db` 文件复制到安全位置；确认可以删除旧程序和数据后，在管理员 PowerShell 运行发布包中的 `./Uninstall-Server.ps1 -RemoveData`，确认 `C:\ProgramData\PCMonitorServer` 不存在后再重新安装。不要直接手工删除该目录。 |
| 离线 Python 安装失败或曾经中断安装 | 不要手工删除运行时目录。使用发布包中的 `Uninstall-Server.ps1 -RemoveData` 清理旧试装后重试；安装脚本会处理残留 Python 注册并验证 `python.exe` 是否可用。 |
| 安装结束后健康检查失败、浏览器显示 502 或无法连接 | 先不要安装 Agent。以管理员身份执行 `Get-ScheduledTask -TaskName PCMonitorServer`，再查看 `Get-Content C:\ProgramData\PCMonitorServer\logs\server.log -Tail 80`。确认端口未被占用、任务状态为 `Running` 后，再执行 `Invoke-RestMethod http://127.0.0.1:8080/health`。仍失败时，保留日志并按上一行的清理流程重新安装。 |
| 管理员浏览器返回 403 | `DashboardAllowedIPs` 中未填写实际打开仪表盘的管理员电脑 IPv4 地址，或管理员电脑更换了地址。修正配置并在维护窗口重新部署；不要用 `0.0.0.0/0` 放开仪表盘。 |

## 3. 在每台客户端安装 Agent

1. 将发布包中 `agent-installer\PCMonitorAgentInstaller.exe` 复制到目标电脑。该单文件程序已内置 Agent、Win7 兼容计划任务脚本和固定服务器地址 `http://10.142.88.84:8080`。
2. 使用要被监测的 Windows 用户登录该电脑，双击 `PCMonitorAgentInstaller.exe`，在 UAC 提示时使用**同一用户**确认管理员权限。程序会为当前用户创建 `PCMonitorAgent` 登录计划任务，并立即启动 Agent；支持 Win7 SP1、Win10 和 Win11，不要求 `Get-ScheduledTask` 命令存在。
3. 安装成功后，检查任务和进程：

   ```powershell
   schtasks.exe /Query /TN PCMonitorAgent /FO LIST /V
   Get-Process pc-monitor-agent
   ```

   任务应显示为 `Running`，并出现一个或两个同名 Agent 进程。

4. 注销并重新登录该用户，等待最多 1 分钟后回到管理员电脑刷新仪表盘。设备应出现。若未出现，先查看客户端日志：

   ```powershell
   Get-Content "$env:LOCALAPPDATA\PCMonitorAgent\agent.log" -Tail 80
   ```

   服务器地址需要改动时，必须重新生成单文件安装包；也可以改用备用 `install.bat` 与 `config.yaml`。再以当前登录用户在 Agent 安装目录中手工测试一次：

   ```powershell
   & "$env:LOCALAPPDATA\PCMonitorAgent\pc-monitor-agent.exe" --config "$env:LOCALAPPDATA\PCMonitorAgent\config.yaml" --once
   Get-Content "$env:LOCALAPPDATA\PCMonitorAgent\agent.log" -Tail 20
   ```

   若命令成功，日志中会出现 `Heartbeat sent`，随后自动退出；这是一次性连通性测试。若提示连接失败，核对服务器健康接口、`AgentNetworks` 网段和客户端 IP；若管理员页面能打开但客户端上报失败，不要将客户端 IP 加入 `DashboardAllowedIPs`，应检查 `AgentNetworks`。

## 4. 试点验收清单

在 Win7、Win10、Win11 各选择一台真实登录设备，逐项验证：

1. 用户登录后 Agent 通过当前用户登录启动项自动启动，仪表盘在 1 分钟内显示设备。
2. 使用键鼠时显示“使用中”；停止输入超过 10 分钟后显示“空闲”。
3. 停止 Agent 或断开网络超过 3 分钟后显示“离线”；恢复后重新在线。
4. 连续使用超过 5 分钟，分时图显示对应小时的分钟数，且不会产生未来时长。
5. 重启服务器后，`PCMonitorServer` 自动恢复并保留既有数据。
6. 在管理员电脑运行：

   ```powershell
   Invoke-RestMethod "http://<服务器IP>:8080/api/machines"
   ```

   应能获得设备列表。

7. 在普通 Agent 电脑运行：

   ```powershell
   Invoke-WebRequest "http://<服务器IP>:8080/" -UseBasicParsing
   ```

   应收到 HTTP `403`；该电脑仍应能正常上报心跳。
8. 手工执行一次备份：

   ```powershell
   C:\ProgramData\PCMonitorServer\scripts\Backup-ServerData.ps1
   Get-ChildItem C:\ProgramData\PCMonitorServer\backups
   ```

9. 在维护窗口内验证恢复。恢复会先自动备份当前数据库，并要求明确确认参数：

   ```powershell
   C:\ProgramData\PCMonitorServer\scripts\Restore-ServerData.ps1 `
     -BackupFile "C:\ProgramData\PCMonitorServer\backups\pc-monitor-<时间>.db" `
     -ConfirmRestore
   ```

## 5. 日常维护与卸载

- 日志：`C:\ProgramData\PCMonitorServer\logs\server.log`
- 数据：`C:\ProgramData\PCMonitorServer\data\pc_monitor.db`
- 备份：`C:\ProgramData\PCMonitorServer\backups`
- 查看任务：`Get-ScheduledTask -TaskName PCMonitorServer,PCMonitorBackup`
- 停止服务器：`Stop-ScheduledTask -TaskName PCMonitorServer`
- 卸载服务器并保留数据：`C:\ProgramData\PCMonitorServer\scripts\Uninstall-Server.ps1`
- 删除服务器程序和数据：`C:\ProgramData\PCMonitorServer\scripts\Uninstall-Server.ps1 -RemoveData`
- 卸载客户端：使用同一用户双击 `PCMonitorAgentUninstaller.exe` 并在 UAC 提示时确认。程序会停止并删除 `PCMonitorAgent` 计划任务、兼容清理旧版注册表和 `PCMonitorAgent.cmd` 启动项及 `%LOCALAPPDATA%\PCMonitorAgent`。备用方式为以管理员身份运行 `uninstall.bat`。

未签名 Agent 可能触发 SmartScreen 或杀毒软件提示。试点前应由 IT 核对 `SHA256SUMS.txt`，并按组织策略放行；不要关闭整台电脑的安全防护。获得组织代码签名证书后，再执行签名并重新生成发布包。

## 6. 试点通过后的 HTTPS 升级

1. 从内网 CA 获取服务器证书、私钥和 CA PEM 文件；私钥只允许服务器管理员和运行账户读取。
2. 在服务器 `C:\ProgramData\PCMonitorServer\config\server.env` 末尾加入：

   ```text
   PC_MONITOR_TLS_CERT_FILE=C:\ProgramData\PCMonitorServer\certs\server.crt
   PC_MONITOR_TLS_KEY_FILE=C:\ProgramData\PCMonitorServer\certs\server.key
   ```

3. 将每台客户端 `config.yaml` 改为：

   ```yaml
   server_url: "https://<服务器内网域名或IP>:8080"
   ca_bundle_path: "C:\ProgramData\PCMonitorAgent\ca\internal-ca.pem"
   ```

4. 重启 `PCMonitorServer` 和客户端登录启动项，先在一台客户端验证证书链、心跳和仪表盘，再分批切换。

HTTPS 能保护传输内容，但当前项目仍没有每设备证书、请求签名、仪表盘登录或角色权限；正式生产内网还应继续实施这些控制。
