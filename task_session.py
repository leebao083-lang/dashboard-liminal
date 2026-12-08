"""Persistent one-shot trigger state for Task Session."""

import json
from datetime import date
from pathlib import Path

from exporter import atomic_write


class TaskSessionManager:
    """Remember which scheduled task occurrences have already opened preparation."""

    def __init__(self, state_path):
        self.state_path = Path(state_path)
        self.today = date.today().isoformat()
        self.state = self._load()

    def _load(self):
        try:
            with self.state_path.open("r", encoding="utf-8") as file:
                state = json.load(file)
        except (OSError, json.JSONDecodeError):
            state = {}

        if not isinstance(state, dict) or state.get("_date") != self.today:
            return {"_date": self.today, "triggered": []}

        triggered = state.get("triggered", [])
        if not isinstance(triggered, list):
            triggered = []

        return {"_date": self.today, "triggered": triggered}

    @staticmethod
    def event_id(start_epoch, title):
        return f"{int(start_epoch)}::{title}"

    def _ensure_today(self):
        today = date.today().isoformat()
        if today != self.today:
            self.today = today
            self.state = {"_date": today, "triggered": []}

    def _save(self):
        atomic_write(
            str(self.state_path),
            json.dumps(self.state, indent=4, ensure_ascii=False),
        )

    def claim(self, start_epoch, title):
        """Persist the trigger before launching the overlay to prevent duplicates."""
        self._ensure_today()
        event_id = self.event_id(start_epoch, title)
        if event_id in self.state["triggered"]:
            return False

        self.state["triggered"].append(event_id)
        self._save()
        return True

    def release(self, start_epoch, title):
        """Allow a retry if the overlay process could not be started."""
        self._ensure_today()
        event_id = self.event_id(start_epoch, title)
        if event_id in self.state["triggered"]:
            self.state["triggered"].remove(event_id)
            self._save()
