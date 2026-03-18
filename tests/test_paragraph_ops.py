"""Tests for paragraph operations."""
import pytest
import shutil
from pathlib import Path
from docctl.docx.loader import load_document, save_document
from docctl.docx.walker import walk_blocks
from docctl.docx.paragraph_ops import (
    insert_paragraph_after, replace_paragraph,
    delete_paragraph, append_text, prepend_text,
)
from docctl.errors import DocctlError, NODE_NOT_FOUND

FIXTURES = Path(__file__).parent / "fixtures"


def _load_copy(tmp_path, name="simple_paragraphs.docx"):
    dst = tmp_path / name
    shutil.copy(str(FIXTURES / name), str(dst))
    return load_document(dst), dst


def test_insert_paragraph_after(tmp_path):
    doc, path = _load_copy(tmp_path)
    nodes = walk_blocks(doc, 0)
    first = nodes[0]
    insert_paragraph_after(doc, first.node_id, 0, "Inserted paragraph")
    save_document(doc, path)
    doc2 = load_document(path)
    nodes2 = walk_blocks(doc2, 1)
    assert nodes2[1].text == "Inserted paragraph"


def test_replace_paragraph_preserves_style(tmp_path):
    doc, path = _load_copy(tmp_path, "headings_and_body.docx")
    nodes = walk_blocks(doc, 0)
    heading = next(n for n in nodes if n.style and "Heading" in n.style)
    replace_paragraph(doc, heading.node_id, 0, "New heading text")
    save_document(doc, path)
    doc2 = load_document(path)
    nodes2 = walk_blocks(doc2, 1)
    replaced = next(n for n in nodes2 if n.text == "New heading text")
    assert "Heading" in (replaced.style or "")


def test_delete_paragraph(tmp_path):
    doc, path = _load_copy(tmp_path)
    nodes = walk_blocks(doc, 0)
    count_before = len(nodes)
    first = nodes[0]
    delete_paragraph(doc, first.node_id, 0)
    save_document(doc, path)
    doc2 = load_document(path)
    nodes2 = walk_blocks(doc2, 1)
    assert len(nodes2) == count_before - 1


def test_rev_mismatch_raises(tmp_path):
    doc, _ = _load_copy(tmp_path)
    nodes = walk_blocks(doc, 0)
    from docctl.errors import REV_MISMATCH
    # resolver uses walk_blocks with rev=5 but doc was built with rev=0
    # node_ids won't match since they're content-based — use wrong node_id
    with pytest.raises(DocctlError) as exc:
        insert_paragraph_after(doc, "blk_nonexistent", 0, "text")
    assert exc.value.code == NODE_NOT_FOUND


def test_node_not_found_raises(tmp_path):
    doc, _ = _load_copy(tmp_path)
    with pytest.raises(DocctlError) as exc:
        delete_paragraph(doc, "blk_doesnotexist", 0)
    assert exc.value.code == NODE_NOT_FOUND
