import os
import subprocess
import sys
import logging

from calendar_service import CalendarService
from exporter import write_json
from status_lock import status_lock
from task_manager import TaskManager

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
ICS_PATH = os.path.join(SCRIPT_DIR, "basic.ics")
STATUS_PATH = os.path.join(SCRIPT_DIR, "status.json")
MAIN_PY = os.path.join(SCRIPT_DIR, "main.py")

# Logging to the shared dashboard log so actions are visible in the same place
LOG_PATH = os.path.join(SCRIPT_DIR, "dashboard_app.log")
logger = logging.getLogger("dashboard")
logger.setLevel(logging.INFO)
if not logger.handlers:
    fh = logging.FileHandler(LOG_PATH, encoding="utf-8")
    fh.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    logger.addHandler(fh)


def unmark_current_done():
    """Unmark (undo) only the currently active task."""

    with status_lock(STATUS_PATH):
        service = CalendarService(ICS_PATH, STATUS_PATH)
        service.load_today()

        result = TaskManager(service.events, service.get_done).calculate()

        current_title = result["current_title"]
        current_event = result.get("current_event")

        if current_title in {"No Current Task", "🎉 All tasks done"} or current_event is None:
            logger.info("No current task to unmark")
            return None

        current_start, current_name = current_event
        if not service.get_done(current_name, current_start):
            logger.info("Current task not marked done (cannot unmark): %s", current_name)
            return None

        key = service.event_key(current_start, current_name)
        service.status[key] = False
        write_json(STATUS_PATH, service.status)
        logger.info("Unmarked done: %s (%s)", current_name, current_start.isoformat())

        return current_name


if __name__ == "__main__":
    marked = unmark_current_done()

    # Rebuild dashboard in-process after changing status to avoid spawning new
    # processes or showing UI elements.
    try:
        from main import refresh_dashboard

        refresh_dashboard()
    except Exception:
        logger.exception("In-process refresh failed; falling back to subprocess")
        # Fallback: try to run main.py as a subprocess without window
        try:
            pythonw = None
            import shutil
            python_exe = sys.executable
            pythonw_candidate = os.path.join(os.path.dirname(python_exe), "pythonw.exe")
            if os.path.exists(pythonw_candidate):
                pythonw = pythonw_candidate
            runner = pythonw or python_exe
            subprocess.run([runner, MAIN_PY], cwd=SCRIPT_DIR, check=False, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        except Exception:
            logger.exception("Fallback subprocess refresh failed")
