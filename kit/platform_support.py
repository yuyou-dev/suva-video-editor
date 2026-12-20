"""Platform-specific paths, child processes and non-destructive process checks."""

import json
import os
import subprocess
import sys
from contextlib import contextmanager
from pathlib import Path

HOME = Path(__file__).resolve().parent
RECEIPT = json.loads((HOME / "installed.json").read_bytes())
RUNTIME = HOME.parent / RECEIPT["runtime"]
WIN = os.name == "nt"
FF = RUNTIME / ("ffmpeg.exe" if WIN else "ffmpeg")
FONT = RUNTIME / "NotoSansSC.ttf"


def alive(pid):
    if not isinstance(pid, int) or pid <= 0:
        return False
    if not WIN:
        try:
            os.kill(pid, 0)
            return True
        except ProcessLookupError:
            return False
        except PermissionError:
            return True
    # os.kill(pid, 0) on Windows terminates the process. Query a wait handle instead.
    import ctypes
    from ctypes import wintypes

    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    k.OpenProcess.restype = wintypes.HANDLE
    k.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    k.WaitForSingleObject.restype = wintypes.DWORD
    k.CloseHandle.argtypes = [wintypes.HANDLE]
    handle = k.OpenProcess(0x00100000, False, pid)
    if not handle:
        return ctypes.get_last_error() != 87
    try:
        return k.WaitForSingleObject(handle, 0) != 0
    finally:
        k.CloseHandle(handle)


@contextmanager
def launch_lock():
    filename = HOME / ".desk-launch"
    if filename.is_symlink() or (filename.exists() and filename.stat().st_nlink != 1):
        raise ValueError("导演台锁文件异常")
    with filename.open("a+b") as lock:
        if WIN:
            import msvcrt

            lock.seek(0)
            msvcrt.locking(lock.fileno(), msvcrt.LK_LOCK, 1)
        else:
            import fcntl

            fcntl.flock(lock, fcntl.LOCK_EX)
        yield


def spawn_server():
    args = (
        {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.CREATE_NO_WINDOW}
        if WIN
        else {"start_new_session": True}
    )
    return subprocess.Popen(
        [sys.executable, "-IB", "-X", "utf8", HOME / "ve.py", "serve"],
        cwd=HOME,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        **args,
    )
