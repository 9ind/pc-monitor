"""HTTP 试点环境的来源地址访问控制。"""

import ipaddress
import os
from dataclasses import dataclass


def _split_values(value: str) -> list[str]:
    return [item.strip() for item in value.replace(";", ",").split(",") if item.strip()]


@dataclass(frozen=True)
class AccessPolicy:
    """限制 Agent 上报和仪表盘访问来源。"""

    agent_networks: tuple[ipaddress.IPv4Network | ipaddress.IPv6Network, ...]
    dashboard_ips: tuple[ipaddress.IPv4Address | ipaddress.IPv6Address, ...]
    enforce: bool = False

    @classmethod
    def from_values(
        cls,
        agent_networks: str = "",
        dashboard_ips: str = "",
        enforce: bool = False,
    ) -> "AccessPolicy":
        networks = tuple(
            ipaddress.ip_network(value, strict=False)
            for value in _split_values(agent_networks)
        )
        addresses = tuple(
            ipaddress.ip_address(value) for value in _split_values(dashboard_ips)
        )
        policy = cls(networks, addresses, enforce)
        policy.validate()
        return policy

    @classmethod
    def from_environment(cls) -> "AccessPolicy":
        return cls.from_values(
            os.environ.get("PC_MONITOR_AGENT_NETWORKS", ""),
            os.environ.get("PC_MONITOR_DASHBOARD_ALLOWED_IPS", ""),
            os.environ.get("PC_MONITOR_ENFORCE_ACCESS_CONTROL", "0") == "1",
        )

    def validate(self) -> None:
        if self.enforce and (not self.agent_networks or not self.dashboard_ips):
            raise ValueError(
                "PC_MONITOR_AGENT_NETWORKS and PC_MONITOR_DASHBOARD_ALLOWED_IPS are required"
            )

    @staticmethod
    def _is_loopback(host: str | None) -> bool:
        try:
            return bool(host) and ipaddress.ip_address(host).is_loopback
        except ValueError:
            return False

    @staticmethod
    def _parse_address(host: str | None):
        try:
            return ipaddress.ip_address(host) if host else None
        except ValueError:
            return None

    def allows_agent(self, host: str | None) -> bool:
        """判断来源是否可向心跳接口上报。"""
        if not self.enforce or self._is_loopback(host):
            return True
        address = self._parse_address(host)
        return bool(address) and any(address in network for network in self.agent_networks)

    def allows_dashboard(self, host: str | None) -> bool:
        """判断来源是否可访问仪表盘和查询接口。"""
        if not self.enforce or self._is_loopback(host):
            return True
        address = self._parse_address(host)
        return bool(address) and address in self.dashboard_ips
