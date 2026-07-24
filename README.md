# PC Monitor — Windows PC 使用状态监测系统

局域网内监测多台 Windows 电脑的键鼠使用状态，通过 Web 仪表盘实时查看，并支持按小时历史统计。

## 架构

```
被监测电脑 (Agent Windows 服务)  ──POST /api/heartbeat──▶  中心服务器 (FastAPI + SQLite)
                                                                    │
                                                            Web 仪表盘 (浏览器)
```

## 快速开始

### 1. 部署中心服务器

在一台局域网内固定 IP 的服务器上：

```bash
cd pc-monitor/server
pip install -r requirements.txt
uvicorn main:app --host 0.0.0.0 --port 8080
```

浏览器访问 `http://<服务器IP>:8080` 即可打开仪表盘。

**环境变量（可选）：**

| 变量 | 默认值 | 说明 |
|------|--------|------|
| `PC_MONITOR_DB` | `./pc_monitor.db` | SQLite 数据库路径 |
| `PC_MONITOR_OFFLINE_SECONDS` | `180` | 无心跳多少秒后标记离线 |
| `PC_MONITOR_SHARED_SECRET` | 空 | 与 Agent 共享密钥 |

### 2. 部署 Agent（开发模式）

```bash
cd pc-monitor/agent
pip install -r requirements.txt
```

编辑 `config.yaml`，将 `server_url` 改为服务器地址：

首次部署时，先复制示例配置：

```bash
copy config.example.yaml config.yaml
```

```yaml
server_url: "http://192.168.1.100:8080"
```

调试运行：

```bash
python agent.py --debug
```

单次上报测试：

```bash
python agent.py --once
```

### 3. 部署 Agent（生产模式 — Windows 服务）

1. 在 **Python 3.8** 环境（兼容 Win7）中打包：

```bash
cd pc-monitor/agent
pip install pyinstaller
pyinstaller build.spec
```

2. 将 `dist/pc-monitor-service.exe` 和 `config.yaml` 复制到 `installer/` 目录
3. 以**管理员身份**运行 `installer/install.bat`
4. 服务名：`PCMonitorAgent`，开机自启

卸载：以管理员身份运行 `installer/uninstall.bat`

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

`agent/config.yaml`（从 `agent/config.example.yaml` 复制后按部署环境填写；本机配置不纳入版本控制）：

```yaml
server_url: "http://192.168.1.100:8080"   # 中心服务器地址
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
│   ├── service.py          # Windows 服务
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
pip install -r server/requirements.txt
pip install -r agent/requirements.txt
python test_integration.py
```

## 兼容性

- **Agent**：Windows 7 / 10 / 11（打包需 Python 3.8）
- **Server**：Windows / Linux，Python 3.10+

## 注意事项

- `GetLastInputInfo` 在 RDP 远程桌面会话中同样有效
- 内网部署默认无鉴权；如需防护，设置 `shared_secret` / `PC_MONITOR_SHARED_SECRET`
- Agent 被手动停止后，服务器约 3 分钟将其标记为离线
