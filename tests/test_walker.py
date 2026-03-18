"""Tests for document walker."""
import pytest
from pathlib import Path
from docx import Document
from docctl.docx.walker import walk_blocks
from docctl.docx.loader import load_document


FIXTURES = Path(__file__).parent / "fixtures"


def test_walk_blocks_paragraph_count():
    doc = load_document(FIXTURES / "simple_paragraphs.docx")
    nodes = walk_blocks(doc, 0)
    para_nodes = [n for n in nodes if n.type == "paragraph"]
    assert len(para_nodes) == 10


def test_node_id_stable_across_loads():
    doc1 = load_document(FIXTURES / "simple_paragraphs.docx")
    doc2 = load_document(FIXTURES / "simple_paragraphs.docx")
    nodes1 = walk_blocks(doc1, 0)
    nodes2 = walk_blocks(doc2, 0)
    assert [n.node_id for n in nodes1] == [n.node_id for n in nodes2]


def test_table_nodes_have_cell_summaries():
    doc = load_document(FIXTURES / "simple_table.docx")
    nodes = walk_blocks(doc, 0)
    table_nodes = [n for n in nodes if n.type == "table"]
    assert len(table_nodes) == 1
    tbl = table_nodes[0]
    assert tbl.rows == 3
    assert tbl.cols == 4
    assert len(tbl.cells) == 12


def test_display_addresses():
    doc = load_document(FIXTURES / "headings_and_body.docx")
    nodes = walk_blocks(doc, 0)
    para_nodes = [n for n in nodes if n.type == "paragraph"]
    assert para_nodes[0].display == "p:0"
    assert para_nodes[1].display == "p:1"
