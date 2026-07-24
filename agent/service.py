"""Windows Service wrapper for PC Monitor Agent."""

import logging
import sys
import threading

import servicemanager
import win32event
import win32service
import win32serviceutil

from reporter import AgentLoop, load_config

logger = logging.getLogger(__name__)


class PCMonitorAgentService(win32serviceutil.ServiceFramework):
    _svc_name_ = "PCMonitorAgent"
    _svc_display_name_ = "PC Monitor Agent"
    _svc_description_ = "Monitors keyboard/mouse activity and reports usage status to central server."

    def __init__(self, args):
        win32serviceutil.ServiceFramework.__init__(self, args)
        self.stop_event = win32event.CreateEvent(None, 0, 0, None)
        self._thread = None

    def SvcStop(self):
        self.ReportServiceStatus(win32service.SERVICE_STOP_PENDING)
        win32event.SetEvent(self.stop_event)
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=10)

    def SvcDoRun(self):
        servicemanager.LogMsg(
            servicemanager.EVENTLOG_INFORMATION_TYPE,
            servicemanager.PYS_SERVICE_STARTED,
            (self._svc_name_, ""),
        )
        self.main()

    def main(self):
        logging.basicConfig(
            level=logging.INFO,
            format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        )
        config = load_config()
        loop = AgentLoop(config)
        self._thread = threading.Thread(
            target=loop.run, args=(self.stop_event,), daemon=True
        )
        self._thread.start()
        win32event.WaitForSingleObject(self.stop_event, win32event.INFINITE)


def main():
    if len(sys.argv) == 1:
        servicemanager.Initialize()
        servicemanager.PrepareToHostSingle(PCMonitorAgentService)
        servicemanager.StartServiceCtrlDispatcher()
    else:
        win32serviceutil.HandleCommandLine(PCMonitorAgentService)


if __name__ == "__main__":
    main()
