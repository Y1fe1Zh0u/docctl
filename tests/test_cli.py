"""End-to-end CLI integration tests covering SC-001 to SC-007."""
import json
import shutil
import time
import pytest
from pathlib import Path
from typer.testing import CliRunner
from docctl.cli import app

FIXTURES = Path(__file__).parent / "fixtures"
runner = CliRunner()


def _open_session(tmp_path, fixture="simple_paragraphs.docx"):
    src = tmp_path / fixture
    shutil.copy(str(FIXTURES / fixture), str(src))
    result = runner.invoke(app, ["open", str(src)])
    assert result.exit_code == 0, result.output
    data = json.loads(result.output)
    return data["data"]["session_id"]


def test_sc001_open_outline_inspect_chain(tmp_path, monkeypatch):
    """SC-001: Agent can get full node info in 3 commands."""
    monkeypatch.chdir(tmp_path)
    sid = _open_session(tmp_path)

    # outline
    r = runner.invoke(app, ["outline", sid])
    assert r.exit_code == 0
    outline = json.loads(r.output)
    assert outline["ok"] is True
    blocks = outline["data"]["blocks"]
    assert len(blocks) > 0
    node_id = blocks[0]["node_id"]

    # inspect
    r = runner.invoke(app, ["inspect", sid, node_id])
    assert r.exit_code == 0
    detail = json.loads(r.output)
    assert detail["ok"] is True
    assert detail["data"]["node_id"] == node_id


def test_sc002_rev_mismatch_rejected(tmp_path, monkeypatch):
    """SC-002: Stale rev write is rejected 100%."""
    monkeypatch.chdir(tmp_path)
    sid = _open_session(tmp_path)

    r = runner.invoke(app, ["outline", sid])
    blocks = json.loads(r.output)["data"]["blocks"]
    node_id = blocks[0]["node_id"]

    # first write succeeds with rev=0
    r = runner.invoke(app, ["replace-paragraph", sid, "--target", node_id, "--rev", "0", "--text", "Updated"])
    assert r.exit_code == 0
    new_rev = json.loads(r.output)["rev"]
    assert new_rev == 1

    # second write with old rev=0 must fail
    r = runner.invoke(app, ["replace-paragraph", sid, "--target", node_id, "--rev", "0", "--text", "Should fail"])
    assert r.exit_code == 1
    err = json.loads(r.stderr if hasattr(r, 'stderr') else r.output)
    assert err["error"] == "rev_mismatch"


def test_sc003_auto_snapshot_on_write(tmp_path, monkeypatch):
    """SC-003: Auto snapshot created before every write."""
    monkeypatch.chdir(tmp_path)
    sid = _open_session(tmp_path)

    r = runner.invoke(app, ["outline", sid])
    node_id = json.loads(r.output)["data"]["blocks"][0]["node_id"]

    r = runner.invoke(app, ["replace-paragraph", sid, "--target", node_id, "--rev", "0", "--text", "New text"])
    assert r.exit_code == 0
    snap_id = json.loads(r.output)["snapshot_id"]
    assert snap_id is not None

    r = runner.invoke(app, ["snapshot", "list", sid])
    snaps = json.loads(r.output)["data"]["snapshots"]
    assert any(s["id"] == snap_id for s in snaps)


def test_sc007_save_as_produces_valid_docx(tmp_path, monkeypatch):
    """SC-007: save-as produces a valid .docx file."""
    monkeypatch.chdir(tmp_path)
    sid = _open_session(tmp_path)
    out = tmp_path / "output.docx"

    r = runner.invoke(app, ["save-as", sid, str(out)])
    assert r.exit_code == 0
    assert out.exists()
    # verify it's a valid docx
    from docx import Document
    doc = Document(str(out))
    assert len(doc.paragraphs) > 0


def test_sc006_outline_performance(tmp_path, monkeypatch):
    """SC-006: outline on 100+ paragraph doc completes in <2s."""
    monkeypatch.chdir(tmp_path)
    # create a large doc
    from docx import Document as DocxDoc
    large = tmp_path / "large.docx"
    d = DocxDoc()
    for i in range(120):
        d.add_paragraph(f"Paragraph {i} with some content to make it realistic.")
    d.save(str(large))

    r = runner.invoke(app, ["open", str(large)])
    sid = json.loads(r.output)["data"]["session_id"]

    start = time.time()
    r = runner.invoke(app, ["outline", sid])
    elapsed = time.time() - start

    assert r.exit_code == 0
    assert elapsed < 2.0, f"outline took {elapsed:.2f}s, expected <2s"
    blocks = json.loads(r.output)["data"]["blocks"]
    assert len(blocks) >= 120
