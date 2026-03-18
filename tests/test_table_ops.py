"""Tests for table operations."""
import pytest
import shutil
from pathlib import Path
from docctl.docx.loader import load_document, save_document
from docctl.docx.walker import walk_blocks
from docctl.docx.table_ops import set_cell_text, add_row_after
from docctl.errors import DocctlError, INDEX_OUT_OF_RANGE

FIXTURES = Path(__file__).parent / "fixtures"


def _load_table_doc(tmp_path):
    dst = tmp_path / "simple_table.docx"
    shutil.copy(str(FIXTURES / "simple_table.docx"), str(dst))
    doc = load_document(dst)
    return doc, dst


def _get_table_node(doc):
    nodes = walk_blocks(doc, 0)
    return next(n for n in nodes if n.type == "table")


def test_set_cell_text(tmp_path):
    doc, path = _load_table_doc(tmp_path)
    tbl = _get_table_node(doc)
    set_cell_text(doc, tbl.node_id, 0, 1, 1, "NEW_VALUE")
    save_document(doc, path)
    doc2 = load_document(path)
    tbl2 = _get_table_node(doc2)
    cell = next(c for c in tbl2.cells if c.row == 1 and c.col == 1)
    assert cell.text_preview == "NEW_VALUE"


def test_add_row_after(tmp_path):
    doc, path = _load_table_doc(tmp_path)
    tbl = _get_table_node(doc)
    rows_before = tbl.rows
    add_row_after(doc, tbl.node_id, 0, 1)
    save_document(doc, path)
    doc2 = load_document(path)
    tbl2 = _get_table_node(doc2)
    assert tbl2.rows == rows_before + 1


def test_set_cell_index_out_of_range(tmp_path):
    doc, _ = _load_table_doc(tmp_path)
    tbl = _get_table_node(doc)
    with pytest.raises(DocctlError) as exc:
        set_cell_text(doc, tbl.node_id, 0, 99, 0, "text")
    assert exc.value.code == INDEX_OUT_OF_RANGE


def test_add_row_index_out_of_range(tmp_path):
    doc, _ = _load_table_doc(tmp_path)
    tbl = _get_table_node(doc)
    with pytest.raises(DocctlError) as exc:
        add_row_after(doc, tbl.node_id, 0, 99)
    assert exc.value.code == INDEX_OUT_OF_RANGE
