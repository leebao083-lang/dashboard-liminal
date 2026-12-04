"""A tiny cross-process lock for safe status.json updates on Windows."""

import os
import time
import ctypes
from contextlib import contextmanager
from pathlib import Path


def _owner_is_running(lock_path):
    """Return whether the PID recorded in the lock file is still alive."""
    try:
        with open(lock_path, "r", encoding="ascii") as lock_file:
            owner_pid = int(lock_file.read().strip())
    except (FileNotFoundError, OSError, ValueError):
        return False

    if os.name == "nt":
        process_query_limited_information = 0x1000
        handle = ctypes.windll.kernel32.OpenProcess(
            process_query_limited_information,
            False,
            owner_pid,
        )
        if handle:
            ctypes.windll.kernel32.CloseHandle(handle)
            return True
        # An access-denied result means the process exists but cannot be
        # inspected from this user context.
        return ctypes.windll.kernel32.GetLastError() == 5

    try:
        os.kill(owner_pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


@contextmanager
def status_lock(status_path, timeout_seconds=10):
    lock_path = Path(status_path).with_suffix(".lock")
    deadline = time.monotonic() + timeout_seconds
    descriptor = None

    while descriptor is None:
        try:
            descriptor = os.open(str(lock_path), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            os.write(descriptor, str(os.getpid()).encode())
        except FileExistsError:
            # A crashed refresher can leave the lock behind and block every
            # subsequent day rollover forever. Recover only when its owner is
            # definitely no longer running.
            if not _owner_is_running(lock_path):
                try:
                    os.unlink(lock_path)
                except FileNotFoundError:
                    pass
                continue
            if time.monotonic() >= deadline:
                raise TimeoutError(f"Timed out waiting for {lock_path.name}")
            time.sleep(0.05)

    try:
        yield
    finally:
        os.close(descriptor)
        try:
            os.unlink(lock_path)
        except FileNotFoundError:
            pass
