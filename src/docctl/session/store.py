"""Session CRUD — create, load, save, delete."""
from __future__ import annotations

import hashlib
import random
import shutil
import string
from datetime import datetime, timezone
from pathlib import Path

from docctl.errors import DocctlError, SESSION_NOT_FOUND
from docctl.models.session import Manifest

import os

# Sessions stored under DOCCTL_SESSIONS_ROOT env var, or ~/.docctl/sessions by default
_SESSIONS_ROOT = Path(os.environ.get("DOCCTL_SESSIONS_ROOT", str(Path.home() / ".docctl" / "sessions")))


def _sessions_root() -> Path:
    return _SESSIONS_ROOT


def _session_dir(session_id: str) -> Path:
    return _sessions_root() / session_id


def _new_session_id() -> str:
    chars = string.ascii_lowercase + string.digits
    return "".join(random.choices(chars, k=6))


def _file_hash(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            h.update(chunk)
    return h.hexdigest()


def create_session(source_path: str) -> Manifest:
    src = Path(source_path).resolve()
    sid = _new_session_id()
    # ensure unique
    while _session_dir(sid).exists():
        sid = _new_session_id()

    sdir = _session_dir(sid)
    sdir.mkdir(parents=True, exist_ok=True)
    (sdir / "snapshots").mkdir()

    working = sdir / "working.docx"
    shutil.copy2(str(src), str(working))

    now = datetime.now(timezone.utc).isoformat()
    manifest = Manifest(
        session_id=sid,
        source_path=str(src),
        working_path=str(working),
        created_at=now,
        updated_at=now,
        rev=0,
        snapshots=[],
        source_hash=_file_hash(str(src)),
    )
    manifest.save(sdir / "manifest.json")
    return manifest


def load_session(session_id: str) -> Manifest:
    sdir = _session_dir(session_id)
    mpath = sdir / "manifest.json"
    if not mpath.exists():
        raise DocctlError(SESSION_NOT_FOUND, f"Session '{session_id}' not found.")
    return Manifest.load(mpath)


def save_manifest(manifest: Manifest) -> None:
    sdir = _session_dir(manifest.session_id)
    manifest.save(sdir / "manifest.json")


def delete_session(session_id: str) -> None:
    sdir = _session_dir(session_id)
    if not sdir.exists():
        raise DocctlError(SESSION_NOT_FOUND, f"Session '{session_id}' not found.")
    shutil.rmtree(str(sdir))


def session_dir(session_id: str) -> Path:
    return _session_dir(session_id)
