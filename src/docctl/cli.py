"""docctl CLI — typer app."""
from __future__ import annotations

import shutil
from pathlib import Path
from typing import Optional

import typer

from docctl.errors import DocctlError
from docctl.output.renderers import render_error, render_success

app = typer.Typer(name="docctl", add_completion=False, no_args_is_help=True)
snapshot_app = typer.Typer(no_args_is_help=True)
app.add_typer(snapshot_app, name="snapshot")


def _err(e: DocctlError) -> None:
    render_error(e.code, e.message, **e.extra)
    raise typer.Exit(1)


# ── Session management ────────────────────────────────────────────────────────

@app.command()
def open(file_path: str = typer.Argument(..., help=".docx file path")):
    """Open a .docx file and create a session."""
    from docctl.session.store import create_session
    p = Path(file_path)
    if not p.exists():
        render_error("file_not_found", f"File not found: {file_path}")
        raise typer.Exit(1)
    if p.suffix.lower() != ".docx":
        render_error("invalid_docx", f"Not a .docx file: {file_path}")
        raise typer.Exit(1)
    # Validate it's a real docx before creating session
    try:
        from docctl.docx.loader import load_document
        load_document(str(p))
    except Exception:
        render_error("invalid_docx", f"File is not a valid .docx: {file_path}")
        raise typer.Exit(1)
    try:
        manifest = create_session(str(p))
        render_success({"session_id": manifest.session_id, "source_path": manifest.source_path, "rev": manifest.rev})
    except DocctlError as e:
        _err(e)


@app.command()
def close(session_id: str = typer.Argument(...)):
    """Close a session and remove working files."""
    from docctl.session.store import delete_session
    try:
        delete_session(session_id)
        render_success({"session_id": session_id, "closed": True})
    except DocctlError as e:
        _err(e)


@app.command()
def save(
    session_id: str = typer.Argument(...),
    force: bool = typer.Option(False, "--force", help="Overwrite even if source changed externally"),
):
    """Save working copy back to source file."""
    from docctl.session.store import load_session, save_manifest, _file_hash
    try:
        manifest = load_session(session_id)
        src = Path(manifest.source_path)
        if not force and manifest.source_hash and src.exists():
            current_hash = _file_hash(str(src))
            if current_hash != manifest.source_hash:
                render_error(
                    "source_changed",
                    f"Source file '{manifest.source_path}' was modified externally. Use --force to overwrite, or save-as to a new path.",
                )
                raise typer.Exit(1)
        shutil.copy2(manifest.working_path, manifest.source_path)
        # Update stored hash to match what we just wrote
        manifest.source_hash = _file_hash(manifest.source_path)
        save_manifest(manifest)
        render_success({"saved_to": manifest.source_path})
    except DocctlError as e:
        _err(e)


@app.command(name="save-as")
def save_as(
    session_id: str = typer.Argument(...),
    output_path: str = typer.Argument(...),
):
    """Save working copy to a new path."""
    from docctl.session.store import load_session
    try:
        manifest = load_session(session_id)
        out = Path(output_path)
        shutil.copy2(manifest.working_path, str(out))
        render_success({"saved_to": str(out.resolve())})
    except DocctlError as e:
        _err(e)


# ── Read-only queries ─────────────────────────────────────────────────────────

@app.command()
def outline(session_id: str = typer.Argument(...)):
    """Show document structure as JSON."""
    from docctl.session.store import load_session
    from docctl.docx.loader import load_document
    from docctl.docx.query import outline as _outline
    try:
        manifest = load_session(session_id)
        doc = load_document(manifest.working_path)
        nodes = _outline(doc, manifest.rev)
        render_success({
            "session_id": session_id,
            "rev": manifest.rev,
            "blocks": [n.to_dict() for n in nodes],
        })
    except DocctlError as e:
        _err(e)


@app.command()
def inspect(
    session_id: str = typer.Argument(...),
    node_id: str = typer.Argument(..., help="node_id or cell_id"),
):
    """Inspect a node or cell in detail."""
    from docctl.session.store import load_session
    from docctl.docx.loader import load_document
    from docctl.docx.query import inspect_node
    try:
        manifest = load_session(session_id)
        doc = load_document(manifest.working_path)
        data = inspect_node(doc, node_id, manifest.rev)
        render_success(data)
    except DocctlError as e:
        _err(e)


@app.command()
def stats(session_id: str = typer.Argument(...)):
    """Show document statistics."""
    from docctl.session.store import load_session
    from docctl.docx.loader import load_document
    from docctl.docx.query import stats as _stats
    try:
        manifest = load_session(session_id)
        doc = load_document(manifest.working_path)
        data = _stats(doc)
        data["session_id"] = session_id
        data["rev"] = manifest.rev
        render_success(data)
    except DocctlError as e:
        _err(e)


@app.command()
def search(
    session_id: str = typer.Argument(...),
    keyword: str = typer.Argument(...),
):
    """Search for keyword in document."""
    from docctl.session.store import load_session
    from docctl.docx.loader import load_document
    from docctl.docx.query import search as _search
    try:
        manifest = load_session(session_id)
        doc = load_document(manifest.working_path)
        matches = _search(doc, keyword, manifest.rev)
        render_success({"keyword": keyword, "matches": matches})
    except DocctlError as e:
        _err(e)


# ── Paragraph editing (Phase 4) ───────────────────────────────────────────────

@app.command(name="insert-paragraph")
def insert_paragraph(
    session_id: str = typer.Argument(...),
    after: str = typer.Option(..., "--after", help="node_id to insert after"),
    rev: int = typer.Option(..., "--rev"),
    text: str = typer.Option(..., "--text"),
    style: Optional[str] = typer.Option(None, "--style"),
):
    """Insert a new paragraph after a node."""
    from docctl.session.write_op import execute_write_op
    from docctl.docx.paragraph_ops import insert_paragraph_after
    try:
        def op(doc, manifest):
            return insert_paragraph_after(doc, after, manifest.rev, text, style)
        result = execute_write_op(session_id, rev, op)
        render_success(result["data"], {"rev": result["rev"], "snapshot_id": result["snapshot_id"]})
    except DocctlError as e:
        _err(e)


@app.command(name="replace-paragraph")
def replace_paragraph(
    session_id: str = typer.Argument(...),
    target: str = typer.Option(..., "--target"),
    rev: int = typer.Option(..., "--rev"),
    text: str = typer.Option(..., "--text"),
):
    """Replace paragraph text."""
    from docctl.session.write_op import execute_write_op
    from docctl.docx.paragraph_ops import replace_paragraph as _replace
    try:
        def op(doc, manifest):
            return _replace(doc, target, manifest.rev, text)
        result = execute_write_op(session_id, rev, op)
        render_success(result["data"], {"rev": result["rev"], "snapshot_id": result["snapshot_id"]})
    except DocctlError as e:
        _err(e)


@app.command(name="delete-paragraph")
def delete_paragraph(
    session_id: str = typer.Argument(...),
    target: str = typer.Option(..., "--target"),
    rev: int = typer.Option(..., "--rev"),
):
    """Delete a paragraph."""
    from docctl.session.write_op import execute_write_op
    from docctl.docx.paragraph_ops import delete_paragraph as _delete
    try:
        def op(doc, manifest):
            return _delete(doc, target, manifest.rev)
        result = execute_write_op(session_id, rev, op)
        render_success(result["data"], {"rev": result["rev"], "snapshot_id": result["snapshot_id"]})
    except DocctlError as e:
        _err(e)


@app.command(name="append-text")
def append_text(
    session_id: str = typer.Argument(...),
    target: str = typer.Option(..., "--target"),
    rev: int = typer.Option(..., "--rev"),
    text: str = typer.Option(..., "--text"),
):
    """Append text to a paragraph."""
    from docctl.session.write_op import execute_write_op
    from docctl.docx.paragraph_ops import append_text as _append
    try:
        def op(doc, manifest):
            return _append(doc, target, manifest.rev, text)
        result = execute_write_op(session_id, rev, op)
        render_success(result["data"], {"rev": result["rev"], "snapshot_id": result["snapshot_id"]})
    except DocctlError as e:
        _err(e)


@app.command(name="prepend-text")
def prepend_text(
    session_id: str = typer.Argument(...),
    target: str = typer.Option(..., "--target"),
    rev: int = typer.Option(..., "--rev"),
    text: str = typer.Option(..., "--text"),
):
    """Prepend text to a paragraph."""
    from docctl.session.write_op import execute_write_op
    from docctl.docx.paragraph_ops import prepend_text as _prepend
    try:
        def op(doc, manifest):
            return _prepend(doc, target, manifest.rev, text)
        result = execute_write_op(session_id, rev, op)
        render_success(result["data"], {"rev": result["rev"], "snapshot_id": result["snapshot_id"]})
    except DocctlError as e:
        _err(e)


# ── Style & format (Phase 5) ──────────────────────────────────────────────────

@app.command(name="style-set")
def style_set(
    session_id: str = typer.Argument(...),
    target: str = typer.Option(..., "--target"),
    rev: int = typer.Option(..., "--rev"),
    style: str = typer.Option(..., "--style"),
):
    """Set paragraph style."""
    from docctl.session.write_op import execute_write_op
    from docctl.docx.style_ops import set_style
    try:
        def op(doc, manifest):
            return set_style(doc, target, manifest.rev, style)
        result = execute_write_op(session_id, rev, op)
        render_success(result["data"], {"rev": result["rev"], "snapshot_id": result["snapshot_id"]})
    except DocctlError as e:
        _err(e)


@app.command(name="format-paragraph")
def format_paragraph(
    session_id: str = typer.Argument(...),
    target: str = typer.Option(..., "--target"),
    rev: int = typer.Option(..., "--rev"),
    alignment: str = typer.Option(..., "--alignment", help="left|center|right|justify"),
):
    """Set paragraph alignment."""
    from docctl.session.write_op import execute_write_op
    from docctl.docx.style_ops import set_alignment
    try:
        def op(doc, manifest):
            return set_alignment(doc, target, manifest.rev, alignment)
        result = execute_write_op(session_id, rev, op)
        render_success(result["data"], {"rev": result["rev"], "snapshot_id": result["snapshot_id"]})
    except DocctlError as e:
        _err(e)


@app.command(name="format-run")
def format_run(
    session_id: str = typer.Argument(...),
    target: str = typer.Option(..., "--target"),
    rev: int = typer.Option(..., "--rev"),
    bold: Optional[bool] = typer.Option(None, "--bold/--no-bold"),
    italic: Optional[bool] = typer.Option(None, "--italic/--no-italic"),
    font_size: Optional[float] = typer.Option(None, "--font-size"),
    font_color: Optional[str] = typer.Option(None, "--font-color", help="hex color e.g. FF0000"),
):
    """Format all runs in a paragraph."""
    from docctl.session.write_op import execute_write_op
    from docctl.docx.run_ops import format_runs
    try:
        def op(doc, manifest):
            return format_runs(doc, target, manifest.rev, bold=bold, italic=italic,
                               font_size=font_size, font_color=font_color)
        result = execute_write_op(session_id, rev, op)
        render_success(result["data"], {"rev": result["rev"], "snapshot_id": result["snapshot_id"]})
    except DocctlError as e:
        _err(e)


# ── Table ops (Phase 7) ───────────────────────────────────────────────────────

@app.command(name="table-set-cell")
def table_set_cell(
    session_id: str = typer.Argument(...),
    table: str = typer.Option(..., "--table", help="table node_id"),
    rev: int = typer.Option(..., "--rev"),
    row: int = typer.Option(..., "--row"),
    col: int = typer.Option(..., "--col"),
    text: str = typer.Option(..., "--text"),
):
    """Set table cell text."""
    from docctl.session.write_op import execute_write_op
    from docctl.docx.table_ops import set_cell_text
    try:
        def op(doc, manifest):
            return set_cell_text(doc, table, manifest.rev, row, col, text)
        result = execute_write_op(session_id, rev, op)
        render_success(result["data"], {"rev": result["rev"], "snapshot_id": result["snapshot_id"]})
    except DocctlError as e:
        _err(e)


@app.command(name="table-add-row")
def table_add_row(
    session_id: str = typer.Argument(...),
    table: str = typer.Option(..., "--table", help="table node_id"),
    rev: int = typer.Option(..., "--rev"),
    after: int = typer.Option(..., "--after", help="row index to insert after"),
):
    """Add a row to a table."""
    from docctl.session.write_op import execute_write_op
    from docctl.docx.table_ops import add_row_after
    try:
        def op(doc, manifest):
            return add_row_after(doc, table, manifest.rev, after)
        result = execute_write_op(session_id, rev, op)
        render_success(result["data"], {"rev": result["rev"], "snapshot_id": result["snapshot_id"]})
    except DocctlError as e:
        _err(e)


# ── Snapshot commands (Phase 6) ───────────────────────────────────────────────

@snapshot_app.command(name="create")
def snapshot_create(
    session_id: str = typer.Argument(...),
    label: str = typer.Option(..., "--label"),
):
    """Create a manual snapshot."""
    from docctl.session.store import load_session, save_manifest, session_dir
    from docctl.snapshot.manager import create_snapshot
    try:
        manifest = load_session(session_id)
        sdir = session_dir(session_id)
        snap = create_snapshot(manifest, sdir, label=label, snap_type="manual")
        save_manifest(manifest)
        render_success({"id": snap.id, "label": snap.label, "type": snap.type})
    except DocctlError as e:
        _err(e)


@snapshot_app.command(name="list")
def snapshot_list(session_id: str = typer.Argument(...)):
    """List all snapshots for a session."""
    from docctl.session.store import load_session
    from docctl.snapshot.manager import list_snapshots
    try:
        manifest = load_session(session_id)
        snaps = list_snapshots(manifest)
        render_success({"snapshots": [s.to_dict() for s in snaps]})
    except DocctlError as e:
        _err(e)


@snapshot_app.command(name="restore")
def snapshot_restore(
    session_id: str = typer.Argument(...),
    snapshot_id: str = typer.Argument(...),
):
    """Restore a snapshot."""
    from docctl.session.store import load_session, save_manifest, session_dir
    from docctl.session.locking import SessionLock
    from docctl.snapshot.manager import restore_snapshot
    try:
        manifest = load_session(session_id)
        sdir = session_dir(session_id)
        with SessionLock(sdir):
            new_rev = restore_snapshot(manifest, sdir, snapshot_id)
            manifest.rev = new_rev
            save_manifest(manifest)
        render_success({"restored_from": snapshot_id, "rev": new_rev})
    except DocctlError as e:
        _err(e)


if __name__ == "__main__":
    app()
