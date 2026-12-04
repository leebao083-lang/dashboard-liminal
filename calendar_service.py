import json
import os
from datetime import date, datetime

from icalendar import Calendar
import recurring_ical_events


class CalendarService:

    def __init__(self, ics_path, status_path):
        self.ics_path = ics_path
        self.status_path = status_path

        self.today = None
        self.status = {}
        self.events = []

    @staticmethod
    def event_key(start, title):
        if isinstance(start, datetime):
            start_stamp = start.astimezone().isoformat()
        else:
            start_stamp = str(start)
        return f"{start_stamp}::{title}"

    def load_today(self):

        with open(self.ics_path, "rb") as f:
            cal = Calendar.from_ical(f.read())

        self.today = date.today()

        if not os.path.exists(self.status_path):
            self.status = {}
        else:
            with open(self.status_path, "r", encoding="utf-8") as f:
                self.status = json.load(f)

        today_str = str(self.today)

        if self.status.get("_date") != today_str:
            self.status = {"_date": today_str}

        self.events = []
        legacy_title_status = {}
        for key, value in list(self.status.items()):
            if key != "_date" and isinstance(value, bool):
                legacy_title_status[key] = value

        for component in recurring_ical_events.of(cal).at(self.today):

            start = component.get("dtstart").dt
            title = str(component.get("summary")).strip()

            if isinstance(start, datetime):
                event_date = start.date()
            else:
                event_date = start

            if event_date == self.today:
                self.events.append((start, title))
                key = self.event_key(start, title)
                if key not in self.status:
                    self.status[key] = bool(legacy_title_status.get(title, False))

        self.events.sort(key=lambda x: x[0])

    def get_done(self, title, start=None):
        if start is not None:
            return bool(self.status.get(self.event_key(start, title), False))

        # Backward-compatibility fallback for legacy flat status entries.
        if title in self.status:
            return bool(self.status.get(title, False))

        matches = [
            value
            for key, value in self.status.items()
            if key != "_date" and isinstance(value, bool) and str(key).endswith(f"::{title}")
        ]
        return bool(matches and any(matches))
