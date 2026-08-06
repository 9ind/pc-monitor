import ctypes
import os
import shutil
import subprocess
import sys
from pathlib import Path


SERVER_URL = "http://10.142.88.84:8080"
INSTALL_DIR = Path(os.environ["LOCALAPPDATA"]) / "PCMonitorAgent"
TASK_NAME = "PCMonitorAgent"


def resource_path(name: str) -> Path:
    return Path(getattr(sys, "_MEIPASS", Path(__file__).parent)) / "payload" / name


def show_message(text: str, icon: int) -> None:
    ctypes.windll.user32.MessageBoxW(None, text, "PC Monitor Agent", icon)


def run_powershell(script: Path, arguments) -> None:
    startupinfo = subprocess.STARTUPINFO()
    startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    startupinfo.wShowWindow = 0
    result = subprocess.run(
        [
            "powershell.exe",
            "-NoProfile",
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            str(script),
            *arguments,
        ],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        startupinfo=startupinfo,
        check=False,
    )
    if result.returncode != 0:
        detail = result.stdout.strip() or "No diagnostic output was returned."
        raise RuntimeError(detail)


def remove_legacy_startup() -> None:
    subprocess.run(
        [
            "reg.exe",
            "delete",
            r"HKCU\Software\Microsoft\Windows\CurrentVersion\Run",
            "/v",
            TASK_NAME,
            "/f",
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=False,
    )
    startup_file = (
        Path(os.environ["APPDATA"])
        / "Microsoft"
        / "Windows"
        / "Start Menu"
        / "Programs"
        / "Startup"
        / "PCMonitorAgent.cmd"
    )
    startup_file.unlink(missing_ok=True)


def write_config(config_path: Path) -> None:
    config_path.write_text(
        "\n".join(
            [
                f'server_url: "{SERVER_URL}"',
                'ca_bundle_path: ""',
                "idle_threshold_seconds: 600",
                "poll_interval_seconds: 15",
                "heartbeat_interval_seconds: 60",
                "retry_attempts: 3",
                "retry_delay_seconds: 5",
                'shared_secret: ""',
                "",
            ]
        ),
        encoding="utf-8",
    )


def install() -> None:
    agent_path = INSTALL_DIR / "pc-monitor-agent.exe"
    config_path = INSTALL_DIR / "config.yaml"
    run_powershell(resource_path("Unregister-AgentTask.ps1"), ["-AgentPath", str(agent_path)])
    INSTALL_DIR.mkdir(parents=True, exist_ok=True)
    shutil.copy2(resource_path("pc-monitor-agent.exe"), agent_path)
    write_config(config_path)
    run_powershell(
        resource_path("Register-AgentTask.ps1"),
        ["-AgentPath", str(agent_path), "-ConfigPath", str(config_path)],
    )
    remove_legacy_startup()


def main() -> int:
    try:
        install()
    except Exception as error:
        show_message(f"安装失败。\n\n{error}\n\n请查看 %LOCALAPPDATA%\\PCMonitorAgent\\agent.log。", 0x10)
        return 1
    show_message(
        f"安装完成。\n\n服务器：{SERVER_URL}\n\n客户端已在后台启动。",
        0x40,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
