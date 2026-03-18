"""FileLock wrapper for session locking."""
from pathlib import Path

import filelock

from docctl.errors import DocctlError, SESSION_LOCKED


class SessionLock:
    def __init__(self, session_dir: Path):
        self._lock = filelock.FileLock(str(session_dir / "session.lock"), timeout=10)

    def __enter__(self):
        try:
            self._lock.acquire()
        except filelock.Timeout:
            raise DocctlError(SESSION_LOCKED, "Session is locked by another process. Try again shortly.")
        return self

    def __exit__(self, *args):
        self._lock.release()
