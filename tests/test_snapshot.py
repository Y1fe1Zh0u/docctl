"""Tests for snapshot manager."""
import pytest
import shutil
from pathlib import Path
from docctl.session.store import create_session, load_session, save_manifest, session_dir
from docctl.snapshot.manager import create_snapshot, list_snapshots, restore_snapshot, auto_cleanup
from docctl.errors import DocctlError, SNAPSHOT_NOT_FOUND

FIXTURES = Path(__file__).parent / "fixtures"


def _make_session(tmp_path):
    src = tmp_path / "test.docx"
    shutil.copy(str(FIXTURES / "simple_paragraphs.docx"), str(src))
    return create_session(str(src))


def test_auto_cleanup_keeps_max_20(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    manifest = _make_session(tmp_path)
    sdir = session_dir(manifest.session_id)
    # create 25 auto snapshots
    for i in range(25):
        create_snapshot(manifest, sdir, snap_type="auto")
    auto_cleanup(manifest, sdir)
    auto_snaps = [s for s in manifest.snapshots if s.type == "auto"]
    assert len(auto_snaps) == 20


def test_manual_snapshots_not_cleaned(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    manifest = _make_session(tmp_path)
    sdir = session_dir(manifest.session_id)
    for i in range(22):
        create_snapshot(manifest, sdir, snap_type="auto")
    create_snapshot(manifest, sdir, label="keep-me", snap_type="manual")
    auto_cleanup(manifest, sdir)
    manual_snaps = [s for s in manifest.snapshots if s.type == "manual"]
    assert len(manual_snaps) == 1
    assert manual_snaps[0].label == "keep-me"


def test_restore_snapshot(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    manifest = _make_session(tmp_path)
    sdir = session_dir(manifest.session_id)
    snap = create_snapshot(manifest, sdir, label="before-edit", snap_type="manual")
    new_rev = restore_snapshot(manifest, sdir, snap.id)
    assert new_rev == manifest.rev + 1


def test_snapshot_not_found_raises(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    manifest = _make_session(tmp_path)
    sdir = session_dir(manifest.session_id)
    with pytest.raises(DocctlError) as exc:
        restore_snapshot(manifest, sdir, "snap_999")
    assert exc.value.code == SNAPSHOT_NOT_FOUND
