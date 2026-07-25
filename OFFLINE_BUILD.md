# 离线构建与测试交付

本项目的离线交付以 `agent/requirements.lock` 和 `server/requirements.lock` 为唯一依赖输入。请在受控构建机中下载对应 Python 版本、操作系统和 CPU 架构的 wheel，并将其与 SHA-256 清单、SBOM 和构建日志一起导入隔离网络。

Windows Agent 必须分别在 Windows 7、Windows 10 和 Windows 11 的真实登录用户会话中验证：登录任务启动、键鼠状态切换、断网重试、HTTP 本地测试通信和卸载。代码签名需要组织提供签名证书；仓库不包含私钥，也不会生成伪签名。

当前版本使用 HTTP 仅作本机或隔离测试。不得将其部署到生产内网或公网。
