import sys
from pathlib import Path

from exporter import write_json, write_text

# Số dòng TODO cố định trong dashboard.inc, để ADHDDashboard.ini luôn có
# đủ biến #TODO1#..#TODO20# (dòng thừa sẽ để rỗng, ini tự ẩn qua IfCondition
# dựa theo #TOTAL#). Nếu một ngày có hơn 20 task thì tăng số này lên và
# nhân bản thêm block [TODOxx] tương ứng trong ADHDDashboard.ini.
MAX_TODO = 20


class DashboardWriter:

    def export(self, dashboard, paths):

        # Ghi JSON
        write_json(
            paths.DASHBOARD_JSON,
            dashboard,
        )

        # Sinh dashboard.inc
        p = dashboard["progress"]
        c = dashboard["current"]
        n = dashboard["next"]
        actions = dashboard["actions"]

        done_enabled = actions["can_done"]
        undo_enabled = actions["can_undo"]

        def button_variables(name, enabled, action):
            if enabled:
                return [
                    f"{name}_FILL={action['fill']}",
                    f"{name}_HOVER_FILL={action['hover_fill']}",
                    f"{name}_BORDER={action['border']}",
                    f"{name}_HOVER_BORDER={action['hover_border']}",
                    f"{name}_LABEL={action['label']}",
                    f'{name}_ACTION=[!CommandMeasure {action["measure"]} "Run"]',
                ]
            return [
                f"{name}_FILL=56,61,70,220",
                f"{name}_HOVER_FILL=56,61,70,220",
                f"{name}_BORDER=118,125,138,70",
                f"{name}_HOVER_BORDER=118,125,138,70",
                f"{name}_LABEL=145,152,164,255",
                f"{name}_ACTION=",
            ]

        # Place progress variables at the top so the skin can render the
        # progress bar first. Also provide a human-readable percent string.
        python_exe = Path(sys.executable)
        if python_exe.name.lower() == "python.exe":
            pythonw_exe = python_exe.with_name("pythonw.exe")
            if pythonw_exe.is_file():
                python_exe = pythonw_exe

        backend_dir = Path(__file__).resolve().parent

        lines = [
            "[Variables]",
            f"PYTHON_EXE={python_exe}",
            f"BACKEND_DIR={backend_dir}",
            f"PROGRESS={p['value']}",
            f"PROGRESS_PERCENT={p['value']}%",
            f"COMPLETED={p['completed']}",
            f"TOTAL={p['total']}",
            f"COLOR={p['color']}",
            f"CURRENT={c['title']}",
            f"NEXT={n['title']}",
            f"NEXT_TIME={n['start']}",
            f"NEXT_EPOCH={n.get('start_epoch', 0)}",
            f"CURRENT_EPOCH={c.get('start_epoch', 0)}",
            f"PREVIOUS_EPOCH={dashboard.get('previous', {}).get('start_epoch', 0)}",
            f"COUNTDOWN={n['countdown']}",
            # OVERDUE text is kept for backward compatibility but is now
            # computed live by the skin using PREVIOUS_EPOCH (so it can show seconds).
            f"OVERDUE={dashboard.get('overdue', '')}",
            f"CAN_DONE={int(actions['can_done'])}",
            f"CAN_UNDO={int(actions['can_undo'])}",
            f"DONE_ACTIVE_HIDDEN={int(not done_enabled)}",
            f"DONE_DISABLED_HIDDEN={int(done_enabled)}",
            f"UNDO_ACTIVE_HIDDEN={int(not undo_enabled)}",
            f"UNDO_DISABLED_HIDDEN={int(undo_enabled)}",

        ]
        lines += button_variables(
            "DONE",
            done_enabled,
            {
                "fill": "92,185,196,235",
                "hover_fill": "116,211,220,255",
                "border": "122,211,218,130",
                "hover_border": "154,231,236,190",
                "label": "19,31,34,255",
                "measure": "RunDone",
            },
        )
        lines += button_variables(
            "UNDO",
            undo_enabled,
            {
                "fill": "73,53,69,225",
                "hover_fill": "96,70,91,245",
                "border": "196,154,184,85",
                "hover_border": "196,154,184,145",
                "label": "248,242,249,255",
                "measure": "RunUndo",
            },
        )

        todo = dashboard["todo"]

        for i in range(1, MAX_TODO + 1):
            if i <= len(todo):
                task = todo[i - 1]
                mark = "☑" if task["status"] == "done" else "☐"
                lines.append(f"TODO{i}={mark} {task['time']} | {task['title']}")
            else:
                # Giữ biến rỗng thay vì bỏ hẳn, để Rainmeter không hiện
                # literal "#TODOx#" khi số task ít hơn MAX_TODO.
                lines.append(f"TODO{i}=")

        write_text(
            paths.DASHBOARD_INC,
            "\n".join(lines),
            # Rainmeter KHONG doc dang tin cay UTF-8 (co hay khong co BOM)
            # cho file .ini/.inc - no can UTF-16 LE co BOM. Python encoding
            # "utf-16" tu dong ghi BOM + little-endian tren Windows.
            encoding="utf-16",
        )
