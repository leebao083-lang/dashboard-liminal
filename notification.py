import winsound
from datetime import datetime


class NotificationService:

    def __init__(
        self,
        last_task_file,
        sound_file,
        debug_file,
    ):
        self.last_task_file = last_task_file
        self.sound_file = sound_file
        self.debug_file = debug_file

    def get_last_task(self):
        try:
            with open(self.last_task_file, "r", encoding="utf-8") as f:
                return f.read().strip()
        except FileNotFoundError:
            return ""

    def save_last_task(self, title):

        with open(self.last_task_file, "w", encoding="utf-8") as f:
            f.write(title)

    def log(self, text):

        with open(self.debug_file, "a", encoding="utf-8") as f:
            f.write(f"{datetime.now()} | {text}\n")

    def notify(self, current_title):

        last_task = self.get_last_task()

        self.log(f"CURRENT={current_title} | LAST={last_task}")

        if (
            current_title != "No Current Task"
            and current_title != "🎉 All tasks done"
            and current_title != last_task
        ):

            self.log("PLAY SOUND NOW")

            winsound.PlaySound(self.sound_file, winsound.SND_FILENAME)

            self.save_last_task(current_title)

        return last_task
