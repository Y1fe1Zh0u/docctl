"""Tests for session store."""
import pytest
from pathlib import Path
from docctl.session.store import create_session, load_session, delete_session, save_manifest


def test_create_session_generates_id(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    src = tmp_path / "test.docx"
    # copy fixture
    import shutil
    shutil.copy(str(Path(__file__).parent / "fixtures/simple_paragraphs.docx"), str(src))
    manifest = create_session(str(src))
    assert len(manifest.session_id) == 6
    assert manifest.rev == 0
    assert manifest.session_id.isalnum()


def test_load_session_raises_on_missing(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    from docctl.errors import DocctlError, SESSION_NOT_FOUND
    with pytest.raises(DocctlError) as exc:
        load_session("xxxxxx")
    assert exc.value.code == SESSION_NOT_FOUND


def test_delete_session_removes_directory(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    import shutil
    src = tmp_path / "test.docx"
    shutil.copy(str(Path(__file__).parent / "fixtures/simple_paragraphs.docx"), str(src))
    manifest = create_session(str(src))
    sid = manifest.session_id
    delete_session(sid)
    with pytest.raises(Exception):
        load_session(sid)


def test_manifest_json_roundtrip(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    import shutil
    src = tmp_path / "test.docx"
    shutil.copy(str(Path(__file__).parent / "fixtures/simple_paragraphs.docx"), str(src))
    manifest = create_session(str(src))
    loaded = load_session(manifest.session_id)
    assert loaded.session_id == manifest.session_id
    assert loaded.rev == manifest.rev
    assert loaded.source_path == manifest.source_path
