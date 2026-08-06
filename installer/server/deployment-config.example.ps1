# 复制为 deployment-config.ps1 后，填写所有尖括号中的值。
$DeploymentConfig = @{
    ServerAddress = "<SERVER_IP>"
    ServerPort = 8080
    AgentNetworks = @("<AGENT_NETWORK_CIDR>")
    DashboardAllowedIPs = @("<ADMIN_IP>")
    DataDirectory = "C:\ProgramData\PCMonitorServer\data"
    BackupDirectory = "C:\ProgramData\PCMonitorServer\backups"
    BackupRetentionDays = 14
}
