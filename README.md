# PC Monitor — Windows PC 使用状态监测系统（本地测试版）

局域网内监测多台 Windows 电脑的键鼠使用状态，通过 Web 仪表盘实时查看，并支持按小时历史统计。

> **当前安全边界：仅限本机或隔离测试网络。** 本版本允许 HTTP、未实现 Agent 身份认证，且仪表盘对可访问网络开放。它不能用于考勤、绩效、安全审计或正式生产内网。

离线隔离试点的完整操作请阅读 [DEPLOYMENT_GUIDE_CN.md](DEPLOYMENT_GUIDE_CN.md)。试点部署可按来源 IP 限制 Agent 上报和仪表盘访问，但 HTTP 本身仍不能抵御窃听或伪造。

## 架构

```
被监测电脑 (用户登录启动项 Agent)  ──POST /api/heartbeat──▶  中心服务器 (FastAPI + SQLite)
                                                                    │
                                                            Web 仪表盘 (浏览器)
```

## 快速开始

### 1. 部署中心服务器

在一台局域网内固定 IP 的服务器上：

```bash
cd pc-monitor/server
pip install -r requirements.lock
uvicorn main:app --host 127.0.0.1 --port 8080
```

浏览器访问 `http://127.0.0.1:8080` 即可打开仪表盘。需要隔离网络测试时，才将监听地址改为指定内网地址；不要暴露到公网。

**环境变量（可选）：**

| 变量 | 默认值 | 说明 |
|------|--------|------|
| `PC_MONITOR_DB` | `./pc_monitor.db` | SQLite 数据库路径 |
| `PC_MONITOR_OFFLINE_SECONDS` | `180` | 无心跳多少秒后标记离线 |
| `PC_MONITOR_SHARED_SECRET` | 空 | 与 Agent 共享密钥 |
| `PC_MONITOR_RETENTION_DAYS` | `90` | 心跳、事件和统计保留天数 |
| `PC_MONITOR_RATE_LIMIT_PER_MINUTE` | `120` | 每来源 IP 的心跳上限 |
| `PC_MONITOR_MAX_MACHINES` | `500` | 可登记机器数上限 |
| `PC_MONITOR_MAX_REQUEST_BYTES` | `16384` | 单个 HTTP 请求体上限 |
| `PC_MONITOR_TIMEZONE` | `Asia/Shanghai` | 统计自然日与仪表盘时间使用的业务时区 |

### 2. 部署 Agent（开发模式）

```bash
cd pc-monitor/agent
pip install -r requirements.lock
```

编辑 `config.yaml`，将 `server_url` 改为服务器地址：

首次部署时，先复制示例配置：

```bash
copy config.example.yaml config.yaml
```

```yaml
server_url: "http://127.0.0.1:8080"  # HTTP 仅限本机/隔离测试
```

调试运行：

```bash
python agent.py --debug
```

单次上报测试：

```bash
python agent.py --once
```

### 3. 部署 Agent（用户登录启动项）

1. 在 **Python 3.8** 环境（兼容 Win7）中打包：

```bash
cd pc-monitor/agent
pip install pyinstaller
pyinstaller build.spec
```

2. 将 `dist/pc-monitor-agent.exe` 和 `config.yaml` 复制到 `installer/` 目录
3. 发布包中的 `PCMonitorAgentInstaller.exe` 会固定服务器地址、内置 Agent 和 Win7 兼容任务脚本；由要被监测的 Windows 用户双击运行并确认 UAC
4. 单文件安装程序通过 Windows 自带的 `schtasks.exe` 创建当前用户的 `PCMonitorAgent` 登录计划任务，兼容 Win7 SP1、Win10、Win11，并将运行日志写入 `%LOCALAPPDATA%\PCMonitorAgent\agent.log`

卸载：由同一用户运行 `PCMonitorAgentUninstaller.exe`；保留 `installer/uninstall.bat` 作为备用方式

## 判定逻辑

| 状态 | 条件 |
|------|------|
| **使用中** (`in_use`) | 10 分钟内有键盘/鼠标输入 |
| **空闲** (`idle`) | 超过 10 分钟无输入，但 Agent 仍在线 |
| **离线** (`offline`) | 超过 3 分钟未收到 Agent 心跳 |

Agent 每 15 秒本地检测空闲时间；状态变化时立即上报，否则每 60 秒发送心跳。

## API

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/api/heartbeat` | Agent 上报 |
| GET | `/api/machines` | 所有机器当前状态 |
| GET | `/api/stats/{hostname}?date=2026-07-22` | 按小时使用统计 |
| GET | `/health` | 健康检查 |

### Heartbeat 请求示例

```json
{
  "hostname": "PC-ROOM-03",
  "username": "zhangsan",
  "status": "in_use",
  "last_activity": "2026-07-22T14:35:10",
  "idle_seconds": 42,
  "agent_version": "1.0.0"
}
```

## 配置说明

`agent/config.yaml`（从 `agent/config.example.yaml` 复制后按测试环境填写；本机配置不纳入版本控制）：

```yaml
server_url: "http://127.0.0.1:8080"       # HTTP 仅限本机/隔离测试
ca_bundle_path: ""                         # 启用 HTTPS 时填写内网 CA PEM 路径
idle_threshold_seconds: 600                # 空闲阈值（秒）
poll_interval_seconds: 15                  # 本地检测间隔
heartbeat_interval_seconds: 60               # 心跳间隔
retry_attempts: 3                          # 上报失败重试次数
retry_delay_seconds: 5                     # 重试间隔
shared_secret: ""                          # 与服务端一致的密钥（可选）
```

## 目录结构

```
pc-monitor/
├── agent/                  # 客户端 Agent
│   ├── idle_detector.py    # Win32 空闲检测
│   ├── reporter.py         # 上报逻辑
│   ├── agent.py            # CLI 入口
│   ├── config.yaml
│   └── build.spec          # PyInstaller 打包
├── server/                 # 中心服务器
│   ├── main.py             # FastAPI 入口
│   ├── models.py           # 数据模型
│   ├── aggregator.py       # 按小时统计聚合
│   ├── api/                # API 路由
│   └── templates/          # Web 仪表盘
├── installer/              # 安装/卸载脚本
└── test_integration.py     # 集成测试
```

## 测试

```bash
cd pc-monitor
pip install -r server/requirements.lock
pip install -r agent/requirements.lock
python test_integration.py
```

## 兼容性

- **Agent**：Windows 7 / 10 / 11（请在 Python 3.8 构建环境分别生成并验证 32/64 位包）
- **Server**：Windows / Linux，Python 3.10+

## 注意事项

- Agent 作为用户登录启动项运行，以读取该交互会话的输入状态；它不是 Windows 服务。
- HTTP、无 Agent 身份认证和开放仪表盘仅限本机/隔离测试。正式部署前必须引入 HTTPS、设备身份认证与管理访问控制。
- 服务器每 30 秒检查一次离线状态；连续 3 分钟无心跳将标记为离线。
- 本地静态资源不依赖公网 CDN；离线环境也能显示图表。
