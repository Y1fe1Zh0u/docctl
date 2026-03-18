"""Snapshot manager — create, list, restore, auto-cleanup."""
from __future__ import annotations

import shutil
from datetime import datetime, timezone
from pathlib import Path

from docctl.errors import DocctlError, SNAPSHOT_NOT_FOUND
from docctl.models.session import Manifest, Snapshot

_MAX_AUTO_SNAPSHOTS = 20


def _snap_id(manifest: Manifest) -> str:
    n = len(manifest.snapshots) + 1
    return f"snap_{n:03d}"


def _sanitize_label(label: str) -> str:
    """Strip path separators and dangerous characters from label."""
    import re
    sanitized = re.sub(r'[/\\:\x00]', '_', label)
    sanitized = re.sub(r'\.{2,}', '.', sanitized)
    sanitized = sanitized.strip('. \t')
    if not sanitized:
        sanitized = "unnamed"
    return sanitized


def create_snapshot(manifest: Manifest, session_dir: Path, label: str | None = None, snap_type: str = "auto") -> Snapshot:
    now = datetime.now(timezone.utc)
    ts = now.strftime("%Y%m%dT%H%M%S")
    if label is None:
        label = f"auto-{manifest.rev}-{ts}"

    snap_id = _snap_id(manifest)
    safe_label = _sanitize_label(label)
    # Include snap_id in filename to prevent same-label overwrites
    filename = f"{snap_id}_{safe_label}.docx"
    snap_path = session_dir / "snapshots" / filename

    # Final safety check: resolved path must stay inside snapshots dir
    snapshots_dir = (session_dir / "snapshots").resolve()
    if not snap_path.resolve().is_relative_to(snapshots_dir):
        raise DocctlError("invalid_label", f"Label '{label}' resolves outside snapshots directory.")

    shutil.copy2(manifest.working_path, str(snap_path))

    snap = Snapshot(
        id=snap_id,
        label=label,
        type=snap_type,
        path=f"snapshots/{filename}",
        created_at=now.isoformat(),
        rev_before=manifest.rev,
    )
    manifest.snapshots.append(snap)
    return snap


def list_snapshots(manifest: Manifest) -> list[Snapshot]:
    return list(manifest.snapshots)


def restore_snapshot(manifest: Manifest, session_dir: Path, snapshot_id: str) -> int:
    snap = next((s for s in manifest.snapshots if s.id == snapshot_id), None)
    if snap is None:
        raise DocctlError(SNAPSHOT_NOT_FOUND, f"Snapshot '{snapshot_id}' not found.")

    snap_file = session_dir / snap.path
    if not snap_file.exists():
        raise DocctlError(SNAPSHOT_NOT_FOUND, f"Snapshot file missing: {snap.path}")

    shutil.copy2(str(snap_file), manifest.working_path)
    return manifest.rev + 1


def auto_cleanup(manifest: Manifest, session_dir: Path) -> None:
    auto_snaps = [s for s in manifest.snapshots if s.type == "auto"]
    if len(auto_snaps) <= _MAX_AUTO_SNAPSHOTS:
        return

    to_delete = auto_snaps[: len(auto_snaps) - _MAX_AUTO_SNAPSHOTS]
    delete_ids = {s.id for s in to_delete}

    for snap in to_delete:
        f = session_dir / snap.path
        if f.exists():
            f.unlink()

    manifest.snapshots = [s for s in manifest.snapshots if s.id not in delete_ids]
