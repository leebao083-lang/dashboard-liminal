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
        lines = [
            "[Variables]",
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
                "fill": "39,138,92,220",
                "hover_fill": "48,160,108,245",
                "border": "94,205,147,110",
                "hover_border": "128,230,174,180",
                "label": "238,255,246,255",
                "measure": "RunDone",
            },
        )
        lines += button_variables(
            "UNDO",
            undo_enabled,
            {
                "fill": "102,64,72,185",
                "hover_fill": "129,73,83,220",
                "border": "196,112,123,85",
                "hover_border": "226,139,151,150",
                "label": "251,229,232,255",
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
