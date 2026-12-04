"""Small Windows system-tray controller for the dashboard refresher."""

import logging
import os
import subprocess
import threading
from pathlib import Path

import pystray
from PIL import Image, ImageDraw

REFRESH_SECONDS = 60
RAINMETER_EXE = Path(r"C:\Program Files\Rainmeter\Rainmeter.exe")
RAINMETER_SKIN = r"ADHDDashboard\ADHDDashboard"


def _make_icon_image():
    image = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    draw.ellipse((6, 6, 58, 58), fill=(70, 130, 180, 255))
    draw.rectangle((27, 16, 37, 48), fill=(255, 255, 255, 255))
    return image


def run_tray_app(refresh_dashboard, project_dir: Path):
    """Run the tray icon and refresh dashboard data every minute."""
    logging.basicConfig(
        filename=project_dir / "dashboard_app.log",
        encoding="utf-8",
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
    )
    stop_event = threading.Event()

    def refresh():
        try:
            refresh_dashboard()
            if RAINMETER_EXE.exists():
                subprocess.run(
                    [str(RAINMETER_EXE), "!Refresh", RAINMETER_SKIN],
                    check=False,
                    timeout=5,
                    creationflags=subprocess.CREATE_NO_WINDOW,
                )
            logging.info("Dashboard refreshed")
        except Exception:
            logging.exception("Dashboard refresh failed")

    def refresh_loop():
        while not stop_event.is_set():
            refresh()
            stop_event.wait(REFRESH_SECONDS)

    def refresh_now(icon, item):
        threading.Thread(target=refresh, daemon=True).start()

    def open_project_folder(icon, item):
        os.startfile(str(project_dir))

    def exit_app(icon, item):
        stop_event.set()
        icon.stop()

    icon = pystray.Icon(
        "RainmeterDashboard",
        _make_icon_image(),
        "Rainmeter Dashboard",
        menu=pystray.Menu(
            pystray.MenuItem("Refresh dashboard now", refresh_now),
            pystray.MenuItem("Open project / log folder", open_project_folder),
            pystray.MenuItem("Exit", exit_app),
        ),
    )
    threading.Thread(target=refresh_loop, daemon=True).start()
    icon.run()
