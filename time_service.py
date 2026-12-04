class TimeService:

    def __init__(self):
        pass


from datetime import datetime


class TimeService:

    def __init__(self):
        pass

    def get_countdown(
        self,
        next_task,
        now,
    ):
        if next_task is None:
            return "🎉"

        start, _ = next_task

        seconds_left = max(
            0,
            int((start - now).total_seconds()),
        )

        hours = seconds_left // 3600
        mins = (seconds_left % 3600) // 60

        if hours > 0:
            return f"{hours}h {mins}m left"

        return f"{mins}m left"

    def get_overdue(
        self,
        previous_task,
        get_done,
        now,
    ):
        if previous_task is None:
            return ""

        prev_start, prev_title = previous_task

        if get_done(prev_title, prev_start):
            return ""

        overdue_seconds = int((now - prev_start).total_seconds())

        hours = overdue_seconds // 3600
        mins = (overdue_seconds % 3600) // 60

        return f"⚠️ {hours}h {mins}m overdue"

    def get_time_progress(
        self,
        previous_task,
        next_task,
        now,
    ):
        if previous_task is None or next_task is None:
            return None

        prev_start = previous_task[0]
        next_start = next_task[0]

        total_seconds = (next_start - prev_start).total_seconds()
        elapsed_seconds = (now - prev_start).total_seconds()

        if total_seconds <= 0:
            return None

        percent = min(
            100,
            max(
                0,
                round(elapsed_seconds / total_seconds * 100),
            ),
        )

        return percent
