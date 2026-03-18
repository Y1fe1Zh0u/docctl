"""Write operation context manager — rev validation + auto snapshot."""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from docctl.docx.loader import load_document, save_document
from docctl.errors import DocctlError, REV_MISMATCH
from docctl.session.locking import SessionLock
from docctl.session.store import load_session, save_manifest, session_dir


def execute_write_op(session_id: str, req_rev: int, operation_fn) -> dict:
    """
    Full write flow:
    load_session → lock → verify rev → auto snapshot → load doc
    → operation_fn(doc, manifest) → save doc → inc rev → save manifest → cleanup
    Returns {"rev": new_rev, "snapshot_id": snap_id, "data": op_result}
    """
    from docctl.snapshot.manager import create_snapshot, auto_cleanup

    manifest = load_session(session_id)
    sdir = session_dir(session_id)

    with SessionLock(sdir):
        # re-load inside lock to get latest state
        manifest = load_session(session_id)

        if manifest.rev != req_rev:
            raise DocctlError(
                REV_MISMATCH,
                f"Expected rev {req_rev}, got {manifest.rev}. Run 'outline' to refresh.",
                current_rev=manifest.rev,
            )

        # auto snapshot before write
        snap = create_snapshot(manifest, sdir, snap_type="auto")
        # persist snapshot registration immediately so it's never orphaned
        save_manifest(manifest)

        try:
            # load, operate, save
            doc = load_document(manifest.working_path)
            result = operation_fn(doc, manifest)
            save_document(doc, manifest.working_path)
        except Exception:
            # operation failed — snapshot is already registered, rollback working copy
            import shutil
            snap_file = sdir / snap.path
            if snap_file.exists():
                shutil.copy2(str(snap_file), manifest.working_path)
            raise

        # increment rev
        manifest.rev += 1
        now = datetime.now(timezone.utc).isoformat()
        manifest.updated_at = now
        save_manifest(manifest)

        # cleanup old auto snapshots
        auto_cleanup(manifest, sdir)
        save_manifest(manifest)

    return {"rev": manifest.rev, "snapshot_id": snap.id, "data": result}
