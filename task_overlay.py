"""Fullscreen 60-second Task Session preparation overlay."""

import sys
import time
import tkinter as tk
from datetime import datetime


DURATION_SECONDS = 60
BACKGROUND = "#17151b"
PANEL = "#493545"
ACCENT = "#C49AB8"
FOREGROUND = "#F5EFF4"
MUTED = "#B9AAB5"


def main():
    title = sys.argv[1] if len(sys.argv) > 1 else "Current task"
    try:
        start_epoch = int(sys.argv[2])
        start_label = datetime.fromtimestamp(start_epoch).astimezone().strftime("%H:%M")
    except (IndexError, TypeError, ValueError, OSError):
        start_label = ""

    root = tk.Tk()
    root.configure(bg=BACKGROUND)
    root.attributes("-fullscreen", True)
    root.attributes("-topmost", True)
    root.overrideredirect(True)

    screen_width = root.winfo_screenwidth()
    screen_height = root.winfo_screenheight()

    content = tk.Frame(root, bg=BACKGROUND)
    content.place(relx=0.5, rely=0.5, anchor="center", width=min(920, screen_width - 80))

    tk.Label(
        content,
        text="TASK SESSION",
        font=("Segoe UI", 12, "bold"),
        fg=ACCENT,
        bg=BACKGROUND,
    ).pack(pady=(0, 24))

    tk.Label(
        content,
        text="PREPARE FOR",
        font=("Segoe UI", 11),
        fg=MUTED,
        bg=BACKGROUND,
    ).pack(pady=(0, 12))

    tk.Label(
        content,
        text=title,
        font=("Segoe UI Semibold", 30),
        fg=FOREGROUND,
        bg=BACKGROUND,
        wraplength=min(820, screen_width - 120),
        justify="center",
    ).pack(pady=(0, 12))

    if start_label:
        tk.Label(
            content,
            text=f"SCHEDULED START  ·  {start_label}",
            font=("Segoe UI", 10),
            fg=MUTED,
            bg=BACKGROUND,
        ).pack(pady=(0, 42))
    else:
        tk.Frame(content, bg=BACKGROUND, height=42).pack()

    tk.Label(
        content,
        text="STARTING IN",
        font=("Segoe UI", 10, "bold"),
        fg=MUTED,
        bg=BACKGROUND,
    ).pack(pady=(0, 8))

    countdown = tk.Label(
        content,
        text="60",
        font=("Segoe UI Light", 76),
        fg=ACCENT,
        bg=BACKGROUND,
    )
    countdown.pack()

    track = tk.Canvas(
        content,
        width=min(520, screen_width - 160),
        height=6,
        bg=PANEL,
        highlightthickness=0,
        bd=0,
    )
    track.pack(pady=(26, 0))
    bar_width = min(520, screen_width - 160)
    progress = track.create_rectangle(0, 0, bar_width, 6, fill=ACCENT, width=0)

    started_at = time.monotonic()

    def tick():
        elapsed = time.monotonic() - started_at
        remaining = max(0, DURATION_SECONDS - int(elapsed))
        countdown.configure(text=f"{remaining:02d}")
        filled = max(0, bar_width * (1 - elapsed / DURATION_SECONDS))
        track.coords(progress, 0, 0, filled, 6)

        if elapsed >= DURATION_SECONDS:
            root.destroy()
        else:
            root.after(200, tick)

    root.after(0, tick)
    root.mainloop()


if __name__ == "__main__":
    main()
