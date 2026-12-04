"""Single-instance lock for the long-running dashboard daemon."""

import ctypes
import ctypes.wintypes
import os
from pathlib import Path


def _process_identity(pid):
    if os.name == "nt":
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel32.OpenProcess.argtypes = (
            ctypes.wintypes.DWORD,
            ctypes.wintypes.BOOL,
            ctypes.wintypes.DWORD,
        )
        kernel32.OpenProcess.restype = ctypes.wintypes.HANDLE
        kernel32.QueryFullProcessImageNameW.argtypes = (
            ctypes.wintypes.HANDLE,
            ctypes.wintypes.DWORD,
            ctypes.wintypes.LPWSTR,
            ctypes.POINTER(ctypes.wintypes.DWORD),
        )
        kernel32.QueryFullProcessImageNameW.restype = ctypes.wintypes.BOOL
        kernel32.GetProcessTimes.argtypes = (
            ctypes.wintypes.HANDLE,
            ctypes.POINTER(ctypes.wintypes.FILETIME),
            ctypes.POINTER(ctypes.wintypes.FILETIME),
            ctypes.POINTER(ctypes.wintypes.FILETIME),
            ctypes.POINTER(ctypes.wintypes.FILETIME),
        )
        kernel32.GetProcessTimes.restype = ctypes.wintypes.BOOL
        kernel32.CloseHandle.argtypes = (ctypes.wintypes.HANDLE,)
        kernel32.CloseHandle.restype = ctypes.wintypes.BOOL
        handle = kernel32.OpenProcess(0x1000, False, pid)
        if not handle:
            return None

        try:
            image_path = ctypes.create_unicode_buffer(32768)
            image_length = ctypes.wintypes.DWORD(len(image_path))
            if not kernel32.QueryFullProcessImageNameW(
                handle, 0, image_path, ctypes.byref(image_length)
            ):
                return None

            creation = ctypes.wintypes.FILETIME()
            exit_time = ctypes.wintypes.FILETIME()
            kernel_time = ctypes.wintypes.FILETIME()
            user_time = ctypes.wintypes.FILETIME()
            if not kernel32.GetProcessTimes(
                handle,
                ctypes.byref(creation),
                ctypes.byref(exit_time),
                ctypes.byref(kernel_time),
                ctypes.byref(user_time),
            ):
                return None

            creation_ticks = (creation.dwHighDateTime << 32) | creation.dwLowDateTime
            return image_path.value, creation_ticks
        finally:
            kernel32.CloseHandle(handle)

    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return None
    except PermissionError:
        return ("", None)
    return ("", None)


class DaemonLock:
    def __init__(self, path):
        self.path = Path(path)
        self._descriptor = None

    def acquire(self):
        while True:
            try:
                self._descriptor = os.open(
                    str(self.path),
                    os.O_CREAT | os.O_EXCL | os.O_WRONLY,
                )
                identity = _process_identity(os.getpid())
                token = identity[1] if identity else ""
                os.write(
                    self._descriptor,
                    f"{os.getpid()}|{token}".encode("ascii"),
                )
                return True
            except FileExistsError:
                try:
                    with self.path.open("r", encoding="ascii") as lock_file:
                        lock_value = lock_file.read().strip()
                    owner_parts = lock_value.split("|", maxsplit=1)
                    owner_pid = int(owner_parts[0])
                    owner_token = owner_parts[1] if len(owner_parts) == 2 else None
                except (FileNotFoundError, OSError, ValueError):
                    owner_pid = None
                    owner_token = None

                if owner_pid is not None:
                    identity = _process_identity(owner_pid)
                    if identity:
                        image_path, current_token = identity
                        is_python = Path(image_path).name.lower() in {
                            "python.exe",
                            "pythonw.exe",
                        }
                        same_process = (
                            owner_token == str(current_token)
                            if owner_token
                            else is_python
                        )
                        if is_python and same_process:
                            return False

                try:
                    self.path.unlink()
                except FileNotFoundError:
                    pass

    def release(self):
        if self._descriptor is not None:
            os.close(self._descriptor)
            self._descriptor = None
        try:
            self.path.unlink()
        except FileNotFoundError:
            pass
