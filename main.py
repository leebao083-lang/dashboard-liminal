"""Refresh the Rainmeter dashboard, once or continuously from the tray app."""

import argparse
import json
import sys
from datetime import datetime, time
from pathlib import Path

import paths
from calendar_service import CalendarService
from dashboard import DashboardWriter
from daemon_lock import DaemonLock
from exporter import atomic_write
from notification import NotificationService
from status_lock import status_lock
from task_manager import TaskManager
from time_service import TimeService
from task_session import TaskSessionManager

PROJECT_DIR = Path(__file__).resolve().parent
STATUS_PATH = PROJECT_DIR / "status.json"
ICS_PATH = PROJECT_DIR / "basic.ics"
LAST_TASK_PATH = PROJECT_DIR / "lasttask.txt"
SOUND_DEBUG_PATH = PROJECT_DIR / "sound_debug.txt"
START_SOUND_PATH = PROJECT_DIR / "sounds" / "start.wav"
DAEMON_LOCK_PATH = PROJECT_DIR / "dashboard_daemon.lock"
TASK_SESSION_STATE_PATH = PROJECT_DIR / "task_session_state.json"
TASK_OVERLAY_PATH = PROJECT_DIR / "task_overlay.py"
AUTO_DONE_TITLES = {
    "Ngáy",
    "Đớp",
    "Đi học",
    "Cô Hạnh",
    "BT Cô Hạnh + BT Cô Hiền",
    "Đi Học ĐT",
    "Gym",
    "Cô Hiền",
    "Cô Quỳnh",
}
def configure_console_encoding():
    """Avoid encoding errors when this is run from a batch file."""
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")


def should_auto_done(start, title):
    return title in AUTO_DONE_TITLES or start.hour >= 22


def refresh_dashboard(notify=True):
    """Calculate the current schedule and write the files Rainmeter displays."""
    configure_console_encoding()
    with status_lock(STATUS_PATH):
        calendar_service = CalendarService(str(ICS_PATH), str(STATUS_PATH))
        calendar_service.load_today()
        initial_result = TaskManager(
            calendar_service.events, calendar_service.get_done
        ).calculate()
        now = initial_result["now"]
        # If the computer was off during a routine, close every eligible
        # occurrence up to the current task, not only the current occurrence.
        for start, title in calendar_service.events:
            if start.astimezone() > now:
                break
            if should_auto_done(start, title) and not calendar_service.get_done(
                title, start
            ):
                calendar_service.status[calendar_service.event_key(start, title)] = True
        atomic_write(
            str(STATUS_PATH),
            json.dumps(calendar_service.status, indent=4, ensure_ascii=False),
        )
    result = TaskManager(calendar_service.events, calendar_service.get_done).calculate()
    now = result["now"]
    current_title = result["current_title"]
    current_event = result.get("current_event")
    previous_task = result["previous_task"]
    next_task = result["next_task"]

    if notify:
        NotificationService(
            str(LAST_TASK_PATH), str(START_SOUND_PATH), str(SOUND_DEBUG_PATH)
        ).notify(current_title)

    display_title = current_title
    has_current_task = current_title not in {"No Current Task", "🎉 All tasks done"}
    current_done = False
    if has_current_task and current_event is not None:
        current_done = calendar_service.get_done(current_event[1], current_event[0])
    if current_done:
        display_title += " ✓"

    overdue = ""
    if previous_task:
        previous_start, previous_title = previous_task
        if not calendar_service.get_done(previous_title, previous_start):
            overdue = TimeService().get_overdue(
                previous_task, calendar_service.get_done, now
            )

    todo = []
    for start, title in calendar_service.events:
        event_done = calendar_service.get_done(title, start)
        if event_done:
            task_status = "done"
        elif current_event and current_event[1] == title and current_event[0] == start:
            task_status = "current"
        elif next_task and next_task[1] == title and next_task[0] == start:
            task_status = "next"
        else:
            task_status = "pending"
        todo.append(
            {"time": start.strftime("%H:%M"), "title": title, "status": task_status}
        )

    if next_task:
        start, title = next_task
        # export both human time and epoch seconds so Rainmeter can compute a live countdown
        next_data = {
            "title": title,
            "start": start.strftime("%H:%M:%S"),
            "start_epoch": int(start.timestamp()),
            "countdown": TimeService().get_countdown(next_task, now),
        }
    else:
        next_data = {"title": "No more tasks", "start": "END", "start_epoch": 0, "countdown": "🎉"}

    dashboard = {
        "progress": {
            "value": result["progress"],
            "completed": result["completed"],
            "total": result["total"],
            "color": result["color"],
        },
        "current": {"title": display_title, "start_epoch": int(current_event[0].timestamp()) if current_event else 0},
        # Export previous task epoch so skin can compute overdue live
        "previous": {"start_epoch": int(previous_task[0].timestamp()) if previous_task else 0},
        "overdue": overdue,
        "todo": todo,
        "next": next_data,
        "actions": {
            "can_done": has_current_task and not current_done,
            "can_undo": current_done,
        },
    }
    DashboardWriter().export(dashboard, paths)
    return dashboard


def get_refresh_interval(dashboard):
    """Refresh exported dashboard state without competing with Rainmeter's live Lua timer."""
    return 30


def get_dashboard_state_key(dashboard):
    current_date = datetime.now().date().isoformat()
    current = dashboard.get("current", {}).get("title", "")
    next_data = dashboard.get("next", {})
    next_title = next_data.get("title", "")
    next_start = next_data.get("start", "")
    progress = dashboard.get("progress", {})
    completed = progress.get("completed", 0)
    total = progress.get("total", 0)
    value = progress.get("value", 0)
    return f"{current_date}|{current}|{next_title}|{next_start}|{completed}|{total}|{value}"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--refresh-once", action="store_true")
    args = parser.parse_args()
    if args.refresh_once:
        refresh_dashboard(notify=False)
        return

    # Run headless background refresher (no tray icon)
    import logging
    import subprocess
    import threading

    RAINMETER_EXE = Path(r"C:\Program Files\Rainmeter\Rainmeter.exe")
    # Refresh/update every independently loaded skin that includes dashboard.inc.
    RAINMETER_SKIN = r"ADHDDashboard"
    RAINMETER_SKINS = (
        RAINMETER_SKIN,
        r"ADHDDashboard\DailyProgress",
        r"ADHDDashboard\CurrentTask",
        r"ADHDDashboard\NextTask",
        r"ADHDDashboard\TodoList",
        r"ADHDDashboard\ProgressBar",
        r"ADHDDashboard\DoneButton",
    )

    logging.basicConfig(
        filename=PROJECT_DIR / "dashboard_app.log",
        encoding="utf-8",
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
    )
    stop_event = threading.Event()
    daemon_lock = DaemonLock(DAEMON_LOCK_PATH)
    if not daemon_lock.acquire():
        logging.info("Another dashboard daemon is already running; exiting")
        return

    def send_rm_cmd(args):
        # Existing callers pass the target skin as the final argument.
        command_args = list(args[:-1])
        for skin in RAINMETER_SKINS:
            command = [str(RAINMETER_EXE)] + command_args + [skin]
            try:
                subprocess.run(
                    command,
                    check=False,
                    timeout=5,
                    creationflags=subprocess.CREATE_NO_WINDOW,
                )
            except Exception:
                logging.exception("Rainmeter command failed for %s: %s", skin, command)

    # Lightweight local HTTP command server so the skin can tell the daemon to mark/unmark tasks
    # without spawning external processes. Listens only on localhost for safety.
    from http.server import BaseHTTPRequestHandler, HTTPServer
    import done as done_mod
    import undo as undo_mod

    def start_command_server(host='127.0.0.1', port=8765):
        class CmdHandler(BaseHTTPRequestHandler):
            def log_message(self, format, *args):
                # Avoid noisy stdout; route via logging
                logging.info("HTTPServer: %s", format % args)

            def do_GET(self):
                try:
                    if self.path.startswith('/done'):
                        logging.info('HTTP command: /done received')
                        try:
                            done_mod.mark_current_done()
                        except Exception:
                            logging.exception('Error while marking done')
                        try:
                            refresh_dashboard()
                        except Exception:
                            logging.exception('Error rebuilding dashboard after /done')
                        self.send_response(200)
                        self.end_headers()
                        self.wfile.write(b'OK')
                        return

                    if self.path.startswith('/undo'):
                        logging.info('HTTP command: /undo received')
                        try:
                            undo_mod.unmark_current_done()
                        except Exception:
                            logging.exception('Error while unmarking done')
                        try:
                            refresh_dashboard()
                        except Exception:
                            logging.exception('Error rebuilding dashboard after /undo')
                        self.send_response(200)
                        self.end_headers()
                        self.wfile.write(b'OK')
                        return

                    self.send_response(404)
                    self.end_headers()
                except Exception:
                    logging.exception('Unhandled exception in command handler')
                    try:
                        self.send_response(500)
                        self.end_headers()
                    except Exception:
                        pass

        try:
            httpd = HTTPServer((host, port), CmdHandler)
            t = threading.Thread(target=httpd.serve_forever, daemon=True)
            t.start()
            logging.info('Started command HTTP server on http://%s:%d', host, port)
            return httpd
        except Exception:
            logging.exception('Failed to start command HTTP server')
            return None

    def refresh_loop():
        session_manager = TaskSessionManager(str(TASK_SESSION_STATE_PATH))
        last_state_key = None
        last_sent_next_epoch = None
        last_date = None
        last_can_done = None
        last_can_undo = None
        while not stop_event.is_set():
            dashboard = refresh_dashboard()

            # Start preparation once for each current, unfinished task occurrence.
            current_data = dashboard.get("current", {})
            current_epoch = int(current_data.get("start_epoch", 0) or 0)
            current_task_title = current_data.get("title", "")
            can_start_session = bool(
                dashboard.get("actions", {}).get("can_done", False)
            )
            if can_start_session and current_epoch > 0:
                if session_manager.claim(current_epoch, current_task_title):
                    try:
                        subprocess.Popen(
                            [
                                sys.executable,
                                str(TASK_OVERLAY_PATH),
                                current_task_title,
                                str(current_epoch),
                            ],
                            cwd=str(PROJECT_DIR),
                            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                        )
                        logging.info(
                            "Started Task Session preparation: %s (%s)",
                            current_task_title,
                            current_epoch,
                        )
                    except Exception:
                        session_manager.release(current_epoch, current_task_title)
                        logging.exception(
                            "Could not start Task Session preparation: %s",
                            current_task_title,
                        )

            state_key = get_dashboard_state_key(dashboard)
            current_date = datetime.now().date().isoformat()
            delay = get_refresh_interval(dashboard)

            # Push NEXT_EPOCH (and other lightweight variables) to Rainmeter when it changes.
            next_epoch = dashboard.get("next", {}).get("start_epoch", 0)
            next_title = dashboard.get("next", {}).get("title", "")
            current_title = dashboard.get("current", {}).get("title", "")
            can_done = int(dashboard.get("actions", {}).get("can_done", 0))
            can_undo = int(dashboard.get("actions", {}).get("can_undo", 0))

            if next_epoch != last_sent_next_epoch:
                logging.info("NEXT_EPOCH changed: %s -> %s; updating Rainmeter variables", last_sent_next_epoch, next_epoch)

                send_rm_cmd(["!SetVariable", "NEXT_EPOCH", str(next_epoch), RAINMETER_SKIN])
                send_rm_cmd(["!SetVariable", "NEXT", str(next_title), RAINMETER_SKIN])
                send_rm_cmd(["!SetVariable", "CURRENT", str(current_title), RAINMETER_SKIN])
                # Also push PREVIOUS_EPOCH so the skin can compute overdue live without needing a full refresh.
                prev_epoch = dashboard.get("previous", {}).get("start_epoch", 0)
                send_rm_cmd(["!SetVariable", "PREVIOUS_EPOCH", str(prev_epoch), RAINMETER_SKIN])
                current_epoch = dashboard.get("current", {}).get("start_epoch", 0)
                send_rm_cmd(["!SetVariable", "CURRENT_EPOCH", str(current_epoch), RAINMETER_SKIN])

                # Light update so Rainmeter picks up variable changes without full skin reload.
                send_rm_cmd(["!Update", RAINMETER_SKIN])
                last_sent_next_epoch = next_epoch

            # Push button state only when it changes; repeated Rainmeter commands cause cursor lag.
            if can_done != last_can_done:
                send_rm_cmd(["!SetVariable", "CAN_DONE", str(can_done), RAINMETER_SKIN])
                send_rm_cmd(["!SetVariable", "DONE_ACTIVE_HIDDEN", str(1 - can_done), RAINMETER_SKIN])
                send_rm_cmd(["!SetVariable", "DONE_DISABLED_HIDDEN", str(can_done), RAINMETER_SKIN])
                last_can_done = can_done
            if can_undo != last_can_undo:
                send_rm_cmd(["!SetVariable", "CAN_UNDO", str(can_undo), RAINMETER_SKIN])
                send_rm_cmd(["!SetVariable", "UNDO_ACTIVE_HIDDEN", str(1 - can_undo), RAINMETER_SKIN])
                send_rm_cmd(["!SetVariable", "UNDO_DISABLED_HIDDEN", str(can_undo), RAINMETER_SKIN])
                last_can_undo = can_undo

            # If the whole state key changed (title changes etc), force a variable resend to catch
            # transitions that don't alter next_epoch (for example: day rollover or title-only changes).
            if state_key != last_state_key:
                logging.info("Task boundary changed: %s -> %s; state update detected; forcing variable resend", last_state_key, state_key)
                # resend the core variables so the skin always sees the current day/state
                send_rm_cmd(["!SetVariable", "NEXT_EPOCH", str(next_epoch), RAINMETER_SKIN])
                send_rm_cmd(["!SetVariable", "NEXT", str(next_title), RAINMETER_SKIN])
                send_rm_cmd(["!SetVariable", "CURRENT", str(current_title), RAINMETER_SKIN])
                prev_epoch = dashboard.get("previous", {}).get("start_epoch", 0)
                send_rm_cmd(["!SetVariable", "PREVIOUS_EPOCH", str(prev_epoch), RAINMETER_SKIN])
                current_epoch = dashboard.get("current", {}).get("start_epoch", 0)
                send_rm_cmd(["!SetVariable", "CURRENT_EPOCH", str(current_epoch), RAINMETER_SKIN])

                progress = dashboard.get("progress", {})
                progress_value = int(progress.get("value", 0))
                completed = int(progress.get("completed", 0))
                total = int(progress.get("total", 0))
                send_rm_cmd(["!SetVariable", "PROGRESS", str(progress_value), RAINMETER_SKIN])
                send_rm_cmd(["!SetVariable", "PROGRESS_PERCENT", f"{progress_value}%", RAINMETER_SKIN])
                send_rm_cmd(["!SetVariable", "COMPLETED", str(completed), RAINMETER_SKIN])
                send_rm_cmd(["!SetVariable", "TOTAL", str(total), RAINMETER_SKIN])

                if last_date is not None and current_date != last_date:
                    logging.info("Date changed: %s -> %s; refreshing Rainmeter skin", last_date, current_date)
                    send_rm_cmd(["!Refresh", RAINMETER_SKIN])
                send_rm_cmd(["!Update", RAINMETER_SKIN])

            # If the whole state key changed (title changes etc), force a short delay to catch rapid transitions.
            if state_key != last_state_key:
                logging.info("Task boundary changed: %s -> %s; state update detected", last_state_key, state_key)
                # do not force heavy refresh here; variables already updated above when epoch changed

            logging.info("Dashboard refreshed; next=%s; delay=%ss; state=%s", dashboard.get("next", {}).get("start"), delay, state_key)
            last_state_key = state_key
            last_date = current_date

            if stop_event.wait(delay):
                break

    # Start local command HTTP server for done/undo from the skin
    try:
        start_command_server('127.0.0.1', 8765)
    except Exception:
        logging.exception('Could not start command server')

    threading.Thread(target=refresh_loop, daemon=True).start()

    try:
        # Wait indefinitely until interrupted; keeps process running in background.
        stop_event.wait()
    except KeyboardInterrupt:
        stop_event.set()
    finally:
        daemon_lock.release()


if __name__ == "__main__":
    main()
