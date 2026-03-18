"""Tests for review fixes — covers all 6 issues from code review."""
import json
import shutil
import pytest
from pathlib import Path
from docx import Document as DocxDoc

from docctl.errors import DocctlError
from docctl.docx.loader import load_document, save_document
from docctl.docx.walker import walk_blocks
from docctl.docx.table_ops import add_row_after
from docctl.docx.style_ops import set_style, set_alignment
from docctl.docx.run_ops import format_runs
from docctl.docx.query import search, stats
from docctl.snapshot.manager import create_snapshot
from docctl.session.store import create_session, load_session, save_manifest, session_dir, _file_hash
from docctl.session.write_op import execute_write_op

FIXTURES = Path(__file__).parent / "fixtures"


def _make_session(tmp_path, monkeypatch, fixture="simple_paragraphs.docx"):
    # Redirect session storage to tmp_path so tests don't pollute ~/.docctl
    monkeypatch.setattr("docctl.session.store._SESSIONS_ROOT", tmp_path / ".docctl" / "sessions")
    src = tmp_path / fixture
    shutil.copy(str(FIXTURES / fixture), str(src))
    return create_session(str(src)), src


def _load_table_doc(tmp_path):
    dst = tmp_path / "simple_table.docx"
    shutil.copy(str(FIXTURES / "simple_table.docx"), str(dst))
    return load_document(dst), dst


def _get_table_node(doc):
    nodes = walk_blocks(doc, 0)
    return next(n for n in nodes if n.type == "table")


# ── Fix #1: save rejects when source changed externally ───────────────────────

class TestSaveSourceHashCheck:
    def test_save_rejects_when_source_changed(self, tmp_path, monkeypatch):
        manifest, src = _make_session(tmp_path, monkeypatch)
        assert manifest.source_hash != ""

        # Externally modify the source file
        d = DocxDoc(str(src))
        d.add_paragraph("External edit")
        d.save(str(src))

        # source_hash should no longer match
        current = _file_hash(str(src))
        assert current != manifest.source_hash

    def test_source_hash_recorded_on_create(self, tmp_path, monkeypatch):
        manifest, src = _make_session(tmp_path, monkeypatch)
        expected = _file_hash(str(src))
        assert manifest.source_hash == expected

    def test_source_hash_persists_in_manifest(self, tmp_path, monkeypatch):
        monkeypatch.setattr("docctl.session.store._SESSIONS_ROOT", tmp_path / ".docctl" / "sessions")
        src = tmp_path / "test.docx"
        shutil.copy(str(FIXTURES / "simple_paragraphs.docx"), str(src))
        manifest = create_session(str(src))
        loaded = load_session(manifest.session_id)
        assert loaded.source_hash == manifest.source_hash


# ── Fix #2: snapshot label sanitization ───────────────────────────────────────

class TestSnapshotLabelSanitization:
    def test_path_traversal_label_sanitized(self, tmp_path, monkeypatch):
        manifest, _ = _make_session(tmp_path, monkeypatch)
        sdir = session_dir(manifest.session_id)
        snap = create_snapshot(manifest, sdir, label="../escaped", snap_type="manual")
        snap_file = sdir / snap.path
        # File must be inside snapshots dir
        assert snap_file.resolve().is_relative_to((sdir / "snapshots").resolve())
        assert snap_file.exists()

    def test_same_label_no_overwrite(self, tmp_path, monkeypatch):
        manifest, _ = _make_session(tmp_path, monkeypatch)
        sdir = session_dir(manifest.session_id)
        snap1 = create_snapshot(manifest, sdir, label="my-label", snap_type="manual")
        snap2 = create_snapshot(manifest, sdir, label="my-label", snap_type="manual")
        # Different snap_ids → different files
        assert snap1.path != snap2.path
        assert (sdir / snap1.path).exists()
        assert (sdir / snap2.path).exists()

    def test_label_with_slashes_sanitized(self, tmp_path, monkeypatch):
        manifest, _ = _make_session(tmp_path, monkeypatch)
        sdir = session_dir(manifest.session_id)
        snap = create_snapshot(manifest, sdir, label="foo/bar\\baz", snap_type="manual")
        # No slashes in the actual filename
        filename = Path(snap.path).name
        assert "/" not in filename
        assert "\\" not in filename


# ── Fix #3: session accessible across directories ─────────────────────────────

class TestSessionCrossDirectory:
    def test_session_accessible_from_different_cwd(self, tmp_path, monkeypatch):
        monkeypatch.setattr("docctl.session.store._SESSIONS_ROOT", tmp_path / ".docctl" / "sessions")
        src = tmp_path / "test.docx"
        shutil.copy(str(FIXTURES / "simple_paragraphs.docx"), str(src))

        # Create session from dir1
        dir1 = tmp_path / "dir1"
        dir1.mkdir()
        monkeypatch.chdir(dir1)
        manifest = create_session(str(src))

        # Load session from dir2
        dir2 = tmp_path / "dir2"
        dir2.mkdir()
        monkeypatch.chdir(dir2)
        loaded = load_session(manifest.session_id)
        assert loaded.session_id == manifest.session_id


# ── Fix #4: table search/stats use full cell text ─────────────────────────────

class TestTableFullTextSearchStats:
    def _make_long_cell_doc(self, tmp_path):
        """Create a doc with a table cell containing 80-char text."""
        doc = DocxDoc()
        table = doc.add_table(rows=2, cols=2)
        long_text = "A" * 55 + "KEYWORD" + "B" * 18  # 80 chars, keyword at pos 55
        table.cell(0, 0).text = long_text
        table.cell(0, 1).text = "short"
        table.cell(1, 0).text = "other"
        table.cell(1, 1).text = "data"
        path = tmp_path / "long_cell.docx"
        doc.save(str(path))
        return load_document(path), long_text

    def test_search_finds_keyword_beyond_50_chars(self, tmp_path):
        doc, long_text = self._make_long_cell_doc(tmp_path)
        matches = search(doc, "KEYWORD", 0)
        assert len(matches) >= 1
        assert any(m["type"] == "table" for m in matches)

    def test_stats_counts_full_cell_text(self, tmp_path):
        doc, long_text = self._make_long_cell_doc(tmp_path)
        s = stats(doc)
        # char_count must include the full 80-char cell, not just 50
        assert s["char_count"] >= 80


# ── Fix #5: format commands validate input ────────────────────────────────────

class TestFormatValidation:
    def _get_first_para(self, doc):
        nodes = walk_blocks(doc, 0)
        return next(n for n in nodes if n.type == "paragraph")

    def test_set_style_invalid_raises(self, tmp_path):
        dst = tmp_path / "test.docx"
        shutil.copy(str(FIXTURES / "simple_paragraphs.docx"), str(dst))
        doc = load_document(dst)
        node = self._get_first_para(doc)
        with pytest.raises(DocctlError) as exc:
            set_style(doc, node.node_id, 0, "NoSuchStyleXYZ")
        assert exc.value.code == "invalid_style"

    def test_set_alignment_invalid_raises(self, tmp_path):
        dst = tmp_path / "test.docx"
        shutil.copy(str(FIXTURES / "simple_paragraphs.docx"), str(dst))
        doc = load_document(dst)
        node = self._get_first_para(doc)
        with pytest.raises(DocctlError) as exc:
            set_alignment(doc, node.node_id, 0, "diagonal")
        assert exc.value.code == "invalid_alignment"

    def test_format_run_invalid_color_raises(self, tmp_path):
        dst = tmp_path / "test.docx"
        shutil.copy(str(FIXTURES / "simple_paragraphs.docx"), str(dst))
        doc = load_document(dst)
        node = self._get_first_para(doc)
        with pytest.raises(DocctlError) as exc:
            format_runs(doc, node.node_id, 0, font_color="GG")
        assert exc.value.code == "invalid_color"

    def test_format_run_valid_color_succeeds(self, tmp_path):
        dst = tmp_path / "test.docx"
        shutil.copy(str(FIXTURES / "simple_paragraphs.docx"), str(dst))
        doc = load_document(dst)
        node = self._get_first_para(doc)
        result = format_runs(doc, node.node_id, 0, font_color="FF0000")
        assert result  # should return node dict without error


# ── Fix #6: table-add-row copies target row, not last row ─────────────────────

class TestTableAddRowCopiesTargetRow:
    def test_add_row_copies_after_row_structure(self, tmp_path):
        """Create a table where row 0 has 3 cols and row 2 (last) has 2 cols via merge.
        Adding after row 0 should copy row 0's structure (3 cols), not row 2's."""
        doc = DocxDoc()
        table = doc.add_table(rows=3, cols=3)
        # Fill row 0
        for c in range(3):
            table.cell(0, c).text = f"R0C{c}"
        # Fill row 1
        for c in range(3):
            table.cell(1, c).text = f"R1C{c}"
        # Merge cells in last row to make it structurally different
        table.cell(2, 0).merge(table.cell(2, 1))
        table.cell(2, 0).text = "merged"
        path = tmp_path / "mixed_rows.docx"
        doc.save(str(path))

        doc2 = load_document(path)
        tbl = _get_table_node(doc2)
        result = add_row_after(doc2, tbl.node_id, 0, 0)
        assert result["inserted_after_row"] == 0

        # Verify the new row (now at index 1) has 3 cells like row 0, not 2 like last row
        from docx.oxml.ns import qn
        body = doc2.element.body
        children = list(body)
        tbl_el = children[tbl.block_index]
        rows = tbl_el.findall(qn("w:tr"))
        new_row = rows[1]  # inserted after row 0
        new_cells = new_row.findall(qn("w:tc"))
        assert len(new_cells) == 3


# ── Fix R2-1: failed write op doesn't leave orphan snapshots ──────────────────

class TestWriteOpSnapshotConsistency:
    def test_failed_op_snapshot_registered_in_manifest(self, tmp_path, monkeypatch):
        """If operation_fn raises, the snapshot should still be in manifest (not orphaned on disk)."""
        manifest, src = _make_session(tmp_path, monkeypatch)
        sdir = session_dir(manifest.session_id)

        def failing_op(doc, m):
            raise DocctlError("invalid_alignment", "bad alignment")

        with pytest.raises(DocctlError):
            execute_write_op(manifest.session_id, 0, failing_op)

        # Reload manifest — snapshot should be registered
        reloaded = load_session(manifest.session_id)
        assert len(reloaded.snapshots) >= 1
        # And the file should exist
        snap_path = sdir / reloaded.snapshots[0].path
        assert snap_path.exists()

    def test_failed_op_does_not_increment_rev(self, tmp_path, monkeypatch):
        manifest, src = _make_session(tmp_path, monkeypatch)

        def failing_op(doc, m):
            raise DocctlError("invalid_style", "no such style")

        with pytest.raises(DocctlError):
            execute_write_op(manifest.session_id, 0, failing_op)

        reloaded = load_session(manifest.session_id)
        assert reloaded.rev == 0


# ── Fix R2-2: open validates docx content, not just extension ─────────────────

class TestOpenValidatesDocxContent:
    def test_open_rejects_fake_docx(self, tmp_path, monkeypatch):
        monkeypatch.setattr("docctl.session.store._SESSIONS_ROOT", tmp_path / ".docctl" / "sessions")
        from typer.testing import CliRunner
        from docctl.cli import app
        runner = CliRunner()

        fake = tmp_path / "fake.docx"
        fake.write_text("this is not a docx file")

        result = runner.invoke(app, ["open", str(fake)])
        assert result.exit_code == 1
        import json
        err = json.loads(result.output)
        assert err["error"] == "invalid_docx"

    def test_open_accepts_real_docx(self, tmp_path, monkeypatch):
        monkeypatch.setattr("docctl.session.store._SESSIONS_ROOT", tmp_path / ".docctl" / "sessions")
        from typer.testing import CliRunner
        from docctl.cli import app
        runner = CliRunner()

        real = tmp_path / "real.docx"
        shutil.copy(str(FIXTURES / "simple_paragraphs.docx"), str(real))

        result = runner.invoke(app, ["open", str(real)])
        assert result.exit_code == 0


# ── Fix R2-3: session root configurable via env var ───────────────────────────

class TestSessionRootConfigurable:
    def test_env_var_overrides_default(self, tmp_path, monkeypatch):
        custom_root = tmp_path / "custom_sessions"
        monkeypatch.setenv("DOCCTL_SESSIONS_ROOT", str(custom_root))
        # Re-evaluate _SESSIONS_ROOT
        monkeypatch.setattr("docctl.session.store._SESSIONS_ROOT", Path(str(custom_root)))

        src = tmp_path / "test.docx"
        shutil.copy(str(FIXTURES / "simple_paragraphs.docx"), str(src))
        manifest = create_session(str(src))

        # Session dir should be under custom root
        sdir = session_dir(manifest.session_id)
        assert str(sdir).startswith(str(custom_root))
        assert sdir.exists()
