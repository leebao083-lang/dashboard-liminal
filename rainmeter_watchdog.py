"""Keep Rainmeter running while the dashboard daemon is active."""

import logging
import subprocess
import sys
import time
from pathlib import Path

from daemon_lock import DaemonLock


PROJECT_DIR = Path(__file__).resolve().parent
RAINMETER_EXE = Path(r"C:\Program Files\Rainmeter\Rainmeter.exe")
WATCHDOG_LOCK = PROJECT_DIR / "rainmeter_watchdog.lock"
MAIN_PY = PROJECT_DIR / "main.py"
# Child skins are refreshed before the root skin so each one reads
# the dashboard.inc generated immediately before this synchronization.
RAINMETER_SKINS = (
    r"ADHDDashboard\\CurrentTask",
    r"ADHDDashboard\\NextTask",
    r"ADHDDashboard\\TodoList",
    r"ADHDDashboard\\ProgressBar",
    r"ADHDDashboard\\DoneButton",
    r"ADHDDashboard\\DailyProgress",
    "ADHDDashboard",
)
CHECK_SECONDS = 120


def rainmeter_is_running():
    result = subprocess.run(
        ["tasklist", "/FI", "IMAGENAME eq Rainmeter.exe", "/NH"],
        capture_output=True,
        text=True,
        check=False,
        creationflags=subprocess.CREATE_NO_WINDOW,
    )
    return "Rainmeter.exe" in result.stdout


def sync_dashboard():
    # Export fresh data first, then reload every skin that consumes dashboard.inc.
    subprocess.run(
        [sys.executable, str(MAIN_PY), "--refresh-once"],
        cwd=str(PROJECT_DIR),
        check=True,
        creationflags=subprocess.CREATE_NO_WINDOW,
    )
    for skin in RAINMETER_SKINS:
        subprocess.run(
            [str(RAINMETER_EXE), "!Refresh", skin],
            check=False,
            timeout=10,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
        logging.info("Requested Rainmeter refresh for %s", skin)


def main():
    logging.basicConfig(
        filename=PROJECT_DIR / "dashboard_app.log",
        encoding="utf-8",
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
    )
    lock = DaemonLock(WATCHDOG_LOCK)
    if not lock.acquire():
        logging.info("Another Rainmeter watchdog is already running")
        return

    try:
        # Rainmeter and the dashboard daemon start independently at logon.
        # Export first, then refresh the skin after Rainmeter has loaded.
        time.sleep(5)
        if RAINMETER_EXE.exists() and not rainmeter_is_running():
            logging.info("Watchdog starting Rainmeter")
            subprocess.Popen(
                [str(RAINMETER_EXE)],
                creationflags=subprocess.CREATE_NO_WINDOW,
            )
            time.sleep(5)
        if RAINMETER_EXE.exists() and rainmeter_is_running():
            try:
                sync_dashboard()
                logging.info("Watchdog synchronized dashboard at startup")
            except (OSError, subprocess.SubprocessError):
                logging.exception("Watchdog startup synchronization failed")

        while True:
            if not rainmeter_is_running() and RAINMETER_EXE.exists():
                logging.info("Watchdog starting Rainmeter")
                subprocess.Popen(
                    [str(RAINMETER_EXE)],
                    creationflags=subprocess.CREATE_NO_WINDOW,
                )
                time.sleep(5)
                try:
                    sync_dashboard()
                    logging.info("Watchdog synchronized dashboard after restart")
                except (OSError, subprocess.SubprocessError):
                    logging.exception("Watchdog restart synchronization failed")
            time.sleep(CHECK_SECONDS)
    finally:
        lock.release()


if __name__ == "__main__":
    main()
