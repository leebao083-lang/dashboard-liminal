import json
import os
import tempfile


def atomic_write(path, text, encoding="utf-8"):
    folder = os.path.dirname(path)
    tmp_name = None

    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            delete=False,
            dir=folder,
            encoding=encoding,
        ) as tmp:

            tmp.write(text)
            tmp_name = tmp.name

        os.replace(tmp_name, path)

    finally:
        if tmp_name and os.path.exists(tmp_name):
            try:
                os.remove(tmp_name)
            except Exception:
                pass


def write_text(path, text, encoding="utf-8"):
    atomic_write(path, str(text), encoding=encoding)


def write_json(path, data):
    atomic_write(
        path,
        json.dumps(
            data,
            indent=4,
            ensure_ascii=False,
        ),
    )
