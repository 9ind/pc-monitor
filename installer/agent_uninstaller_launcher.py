import ctypes
import os
import shutil
import subprocess
import sys
from pathlib import Path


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


def uninstall() -> None:
    agent_path = INSTALL_DIR / "pc-monitor-agent.exe"
    run_powershell(resource_path("Unregister-AgentTask.ps1"), ["-AgentPath", str(agent_path)])
    remove_legacy_startup()
    if INSTALL_DIR.exists():
        shutil.rmtree(INSTALL_DIR)
    if INSTALL_DIR.exists():
        raise RuntimeError(f"客户端目录未能删除：{INSTALL_DIR}")


def main() -> int:
    try:
        uninstall()
    except Exception as error:
        show_message(f"卸载失败。\n\n{error}", 0x10)
        return 1
    show_message("卸载完成。", 0x40)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
