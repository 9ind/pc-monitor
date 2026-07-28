# 离线构建与测试交付

请以 [DEPLOYMENT_GUIDE_CN.md](DEPLOYMENT_GUIDE_CN.md) 作为唯一部署教程。联网构建机使用 `installer\Build-OfflineRelease.ps1` 生成包含 Python 运行时、离线 wheel、Agent、SHA-256 清单、SBOM 和构建日志的发布目录。

发布前必须在 Win7、Win10、Win11 的真实用户登录会话中验证登录任务启动、键鼠状态切换、断网重试、重启恢复和卸载。代码签名需要组织提供证书；仓库不包含私钥，也不会生成伪签名。

当前 HTTP 版本仅可用于隔离试点网络。不得部署到生产内网或公网。
