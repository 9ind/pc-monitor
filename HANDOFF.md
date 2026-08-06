# PC Monitor 项目交接文档

更新时间：2026-07-28
当前分支：`agent/local-monitor-dashboard`

## 1. 这项工作要实现什么

本项目是一个用于内网便利查看终端使用状态的 PC 使用状态监测系统：

- Server：FastAPI + SQLite，提供仪表盘、机器实时状态、按日分时统计和心跳接收接口。
- Agent：Windows 登录用户会话中运行，通过当前用户登录启动项周期上报使用/空闲状态。
- 当前目标：把项目制作成可通过 U 盘或内网共享搬运的 **Windows x64 离线试点部署包**。服务器和客户端都不能访问外网。

当前试点定位仍是“便利查看”，不是考勤、强审计或安全审计系统。试点阶段使用 HTTP；HTTP 会被同网段窃听、篡改或伪造心跳，因此只能用于本机或隔离试点网，正式内网必须切换到内网 CA 签发的 HTTPS，并补齐身份认证与访问审计。

## 2. 已完成的功能与改造

### 2.1 既有项目功能

- 仪表盘已经按需求调整：同页展示终端实时状态和按计算机名、日期选择的分时使用柱状图；图表横轴为 0–23 每小时一个刻度，仅在有数据的柱子上显示分钟数。
- Agent 改为“用户登录时运行”的启动项，不再以 LocalSystem 服务采集交互用户输入，避免 Session 0 导致状态失真。
- 统计与时区逻辑已修复：数据库保存 UTC，业务统计使用 `Asia/Shanghai`；高频心跳不会被错误覆盖，使用时长不会延长到午夜或未来。
- 前端不再依赖公网 Chart.js CDN，断网可加载；对主机名/用户名和前端渲染做了 XSS 防护。
- SQLite 使用单节点、单进程写入、WAL、90 天保留等试点设计。

### 2.2 本轮离线部署交付

已新增以下能力：

1. 联网构建机可执行 `installer/Build-OfflineRelease.ps1`，生成离线发布包。
   - 下载并打包官方 Python 3.10.11 x64（Server）与 Python 3.8.10 x64（兼容 Win7 的 Agent 构建环境）。
   - 下载锁定版本的 Windows x64 wheelhouse。
   - 用 Python 3.8 + PyInstaller 打出 64 位 `pc-monitor-agent.exe`。
   - 生成 `SHA256SUMS.txt`、`RELEASE_MANIFEST.json`、`SBOM.json` 和 `BUILD_LOG.txt`。
   - 发布包不会带入开发机的 `agent/config.yaml`，避免把个人测试配置带入交付物。

2. 服务端离线安装脚本位于 `installer/server/`：
   - `Install-Server.ps1`：离线安装 Python 和依赖，创建数据/日志/备份目录、开机启动任务、每日备份任务和防火墙规则。
   - `Start-Server.ps1`：从受控目录启动 Uvicorn。
   - `Backup-ServerData.ps1`、`Restore-ServerData.ps1`：SQLite 在线备份与带确认的恢复。
   - `Uninstall-Server.ps1`：删除任务和防火墙规则；只有明确使用 `-RemoveData` 才会删除专用数据目录。
   - `Verify-Release.ps1`：安装前核验发布包 SHA-256。

3. HTTP 试点访问限制已经实现：
   - `POST /api/heartbeat` 仅允许指定的 Agent 网段访问。
   - 仪表盘、静态资源和查询 API 仅允许服务器本机与管理员 IP 白名单访问。
   - 安装时必须填写 Agent 网段和管理员 IP；仍使用占位符时脚本会拒绝继续。
   - 未启用 `PC_MONITOR_ENFORCE_ACCESS_CONTROL=1` 时，本地开发环境保持开放，避免影响开发测试。

4. 中文新手部署说明已经写入 `DEPLOYMENT_GUIDE_CN.md`，并由 `README.md`、`OFFLINE_BUILD.md` 入口链接。

## 3. 当前工作区与发布包状态

### 3.1 尚未提交的源码改动

当前所有本轮离线部署改造都还在工作区，**尚未执行 Git 提交或推送**。当前改动包括：

| 文件 | 主要改动 |
| --- | --- |
| `.gitignore` | 忽略发布包、wheelhouse 和构建临时目录。 |
| `README.md`、`OFFLINE_BUILD.md` | 增加离线部署入口与试点安全边界说明。 |
| `DEPLOYMENT_GUIDE_CN.md` | 完整的中文离线部署、验证、恢复和 HTTPS 升级教程。 |
| `installer/Build-OfflineRelease.ps1` | 在线构建离线发布包。 |
| `installer/config.release.yaml` | Agent 安装配置模板，含 `<SERVER_IP>` 占位符。 |
| `installer/agent_installer_launcher.py`、`installer/agent_uninstaller_launcher.py` | 构建固定服务器地址的单文件安装/卸载 EXE。 |
| `installer/install.bat`、`installer/Register-AgentTask.ps1` | 备用安装方式，使用 Win7 兼容的 `schtasks.exe` 创建当前用户登录任务。 |
| `installer/server/*.ps1` | 服务端安装、启动、校验、备份、恢复、卸载及参数模板。 |
| `agent/build-requirements.lock` | 锁定 PyInstaller 打包依赖。 |
| `server/access_control.py` | Agent 网段与管理员白名单访问控制。 |
| `server/backup_database.py` | SQLite 安全备份工具。 |
| `server/main.py` | 启用严格试点访问控制中间件。 |
| `test_integration.py` | 增加访问控制与 SQLite 备份测试。 |

生成的实际离线包位于 `release/pc-monitor-offline-1.0.0/`，大约 81 MB；该目录被 `.gitignore` 忽略，**不会随源码提交到 GitHub**。它应作为离线交付物通过 U 盘或内网共享复制。

### 3.2 已完成的本机验证

以下检查已经在本工作区通过：

- `python test_integration.py`：8/8 通过（含 Access Policy、SQLite Backup、API、仪表盘、时区等）。
- `python -m compileall -q server agent test_integration.py`：通过。
- 全部新增 PowerShell 脚本：语法解析通过。
- 发布包 SHA-256 清单：`Verify-Release.ps1` 通过。
- Server wheelhouse：用 `--no-index` 离线创建虚拟环境并安装依赖通过。
- 打包后的 `pc-monitor-agent.exe --help`：通过。
- 已确认发布包中没有 `agent-source/config.yaml`。

尚未完成、不能宣称完成的验收：真实隔离内网服务器安装、20 多台客户端并发、真实 Win7/Win10/Win11 登录会话安装验收、每日自动备份恢复验收、实际管理员 IP 白名单验收。这些必须由后续部署人员按部署文档执行。

## 4. 一个已定位的部署失败原因（务必记住）

此前分享的排障记录里，服务器并不是“内网访问不到”，而是 Uvicorn 在监听 8080 之前已因导入方式错误退出。

本项目当前 `server/` 内部使用的是同目录导入，例如 `from aggregator import ...`、`from database import ...`。因此必须使用这一套启动约定：

```powershell
Set-Location C:\ProgramData\PCMonitorServer\app\server
C:\ProgramData\PCMonitorServer\runtime\Scripts\python.exe -m uvicorn main:app --host 0.0.0.0 --port 8080
```

不要在 `C:\ProgramData\PCMonitorServer\app` 目录下执行 `uvicorn server.main:app`，也不要为了该命令把同级导入批量改为相对导入。二者混用会依次出现 `ModuleNotFoundError: aggregator`、`ModuleNotFoundError: database` 等错误。

`Start-Server.ps1` 已固化了正确的工作目录和命令，正常部署应只通过计划任务或该脚本启动服务。

如果某台服务器曾按错误方式修改过 `main.py`、`aggregator.py` 等导入，可在确认发布包可信后停止任务，重新复制发布包的 `server/` 和 `Start-Server.ps1` 到安装目录；**不要覆盖** `C:\ProgramData\PCMonitorServer\data` 中的数据库。修复后依次检查日志、8080 监听和本机健康接口。

```powershell
Get-Content C:\ProgramData\PCMonitorServer\logs\server.log -Tail 50
Get-NetTCPConnection -LocalPort 8080 -State Listen
Invoke-RestMethod http://127.0.0.1:8080/health
```

只有本机健康检查成功后，再检查防火墙、管理员 IP 白名单和客户端网段；若远程请求收到 HTTP 403，通常是 `C:\ProgramData\PCMonitorServer\config\server.env` 中的网段或管理员 IP 未正确填写，而不是服务未启动。

## 5. 推荐下一步计划

按以下顺序继续，避免在未验证基础服务前排查网络：

1. **审阅并提交源码**：检查本轮未提交改动，确认无误后提交并推送当前分支。只提交源码和文档，不提交 `release/` 生成包。
   - 验证：`git status` 只剩 `release/` 等被忽略的生成物；GitHub 分支可见新提交。

2. **在联网构建机重建最终交付包（如源码有改动）**：按 `DEPLOYMENT_GUIDE_CN.md` 执行 `Build-OfflineRelease.ps1`，并运行 `Verify-Release.ps1`。
   - 验证：校验全部通过，生成新的 SHA-256 清单。

3. **准备内网参数**：确认服务器固定 IP、Agent 网段 CIDR、管理员电脑 IP、数据盘/备份盘路径；将它们填入发布包的 `installer/server/deployment-config.ps1`。
   - 验证：没有任何 `<...>` 占位符。

4. **先部署一台 Server**：以管理员身份执行 `Install-Server.ps1`；先在服务器本机检查 `/health`、日志和 8080 监听。
   - 验证：本机 `Invoke-RestMethod http://127.0.0.1:8080/health` 成功。

5. **再试点 3 台客户端**：分别挑选 Win7、Win10、Win11 真实登录用户会话，填写相同的 `server_url` 后安装 Agent。
   - 验证：仪表盘看到机器，使用/空闲状态切换正常，停止 Agent 约 3 分钟后变为离线。

6. **完成权限、恢复和规模测试**：验证管理员可访问、非管理员被拒绝、Agent 只能上报；实际跑一次备份和恢复校验；最后扩到约 20 台客户端。
   - 验证：恢复后仪表盘和历史统计正常，日志无持续上报失败。

7. **试点通过后再做 HTTPS 上线改造**：导入内网 CA、Server 证书和客户端 CA 信任链，将 Agent URL 从 `http://` 改为 `https://`。这一步不能被 HTTP 试点结果替代。

## 6. 经验与注意事项

- 不要把“服务端进程未启动”和“防火墙/网络不通”混为一谈。先看本机 `/health`，它失败时先看 `server.log`，无需先改网络。
- 不要手工替换 Uvicorn 导入写法。当前代码是“进入 `app\\server` 后执行 `main:app`”的扁平模块布局；后续若要改成包布局，需要一次性、完整地重构所有内部导入并补回归测试，不能只改一两个文件。
- 生成发布包后，传输到内网前后都要运行 SHA-256 校验；离线安装应始终使用 `--no-index` 的本地 wheelhouse，不能偷偷回退到外网安装。
- Agent 使用未签名试点包，Windows SmartScreen 或杀毒软件可能阻止运行。部署前应由 IT 确认白名单策略；正式交付应加入企业代码签名。
- 当前 HTTP + 无 Agent 身份认证的方案不能防止同网段伪造心跳，也不能保护传输内容。这是用户已接受的隔离试点风险，不得直接扩展到正式生产内网。
- SQLite 适合当前约 20 台终端、单实例 Server 的试点。它不是高可用方案；备份目前在同一台服务器磁盘，只是恢复保障，不是灾备。
- `Install-Server.ps1` 会拒绝覆盖已有部署配置，避免误覆盖。若需要修复现有失败安装，优先用“第 4 节”的修复方式覆盖程序文件，保留 `data/`；不要贸然用卸载脚本的 `-RemoveData`。

## 7. 关键文件入口

- `README.md`：项目总览和安全边界。
- `DEPLOYMENT_GUIDE_CN.md`：给新手的完整离线部署教程。
- `installer/Build-OfflineRelease.ps1`：联网构建机的发布包构建入口。
- `installer/server/deployment-config.example.ps1`：内网参数模板。
- `installer/server/Install-Server.ps1`：Server 离线安装入口。
- `installer/server/Start-Server.ps1`：Server 正确启动方式。
- `installer/agent-installer/install.bat`：客户端 Agent 安装入口（在生成发布包内），通过登录计划任务启动 Agent 并写入本地日志。
- `server/access_control.py`：HTTP 试点访问规则。
