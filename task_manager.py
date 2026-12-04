from datetime import datetime


class TaskManager:

    def __init__(self, events, get_done):

        self.events = events
        self.get_done = get_done

    def calculate(self):

        now = datetime.now().astimezone()

        completed = 0
        current_event = None

        for start, title in self.events:
            if self.get_done(title, start):
                completed += 1

        total = len(self.events)

        progress = round(completed / total * 100) if total else 0

        # Compute a gradient color from red (low) -> yellow (mid) -> green (high)
        def lerp(a, b, t):
            return int(a + (b - a) * t)

        r0, g0, b0 = (220, 50, 50)
        r1, g1, b1 = (240, 200, 50)
        r2, g2, b2 = (39, 138, 92)

        if progress <= 50:
            t = progress / 50 if progress > 0 else 0
            r = lerp(r0, r1, t)
            g = lerp(g0, g1, t)
            b = lerp(b0, b1, t)
        else:
            t = (progress - 50) / 50 if progress < 100 else 1
            r = lerp(r1, r2, t)
            g = lerp(g1, g2, t)
            b = lerp(b1, b2, t)

        color = f"{r},{g},{b}"

        previous_task = None
        next_task = None

        for start, title in self.events:

            if not isinstance(start, datetime):
                continue

            start_local = start.astimezone()

            if start_local <= now:
                previous_task = (start_local, title)

            if start_local > now:
                next_task = (start_local, title)
                break

        all_done = completed == total and total > 0

        if all_done:
            next_task = None

        current_title = "🎉 All tasks done" if all_done else "No Current Task"

        if not all_done:

            for i, (start, title) in enumerate(self.events):

                if not isinstance(start, datetime):
                    continue

                start_local = start.astimezone()

                if i < len(self.events) - 1:
                    next_start = self.events[i + 1][0].astimezone()
                    if start_local <= now < next_start:
                        current_title = title
                        current_event = (start_local, title)
                        break
                else:
                    if start_local <= now:
                        current_title = title
                        current_event = (start_local, title)

        return {
            "now": now,
            "completed": completed,
            "total": total,
            "progress": progress,
            "color": color,
            "previous_task": previous_task,
            "next_task": next_task,
            "current_title": current_title,
            "all_done": all_done,
            "current_event": current_event,
        }
