"""Resolve node_id / cell_id to lxml elements."""
from __future__ import annotations

from docx import Document
from docx.oxml.ns import qn

from docctl.docx.walker import walk_blocks, _cell_id
from docctl.errors import DocctlError, NODE_NOT_FOUND


def resolve_node(doc: Document, node_id: str, rev: int):
    """Return (lxml_element, block_index) for a given node_id."""
    nodes = walk_blocks(doc, rev)
    for node in nodes:
        if node.node_id == node_id:
            body = doc.element.body
            children = list(body)
            return children[node.block_index], node.block_index
    raise DocctlError(NODE_NOT_FOUND, f"Node '{node_id}' not found. Run 'outline' to refresh.")


def resolve_cell(doc: Document, cell_id: str):
    """Return lxml cell element for a given cell_id.

    cell_id format: cell_<hash_prefix>_r<row>c<col>
    We find the table by matching hash_prefix, then index by row/col.
    """
    # parse cell_id
    try:
        # cell_<8chars>_r<row>c<col>
        parts = cell_id.split("_")
        # parts: ['cell', '<hash>', 'r<row>c<col>']
        hash_prefix = parts[1]
        rc = parts[2]
        ri = int(rc.split("c")[0][1:])
        ci = int(rc.split("c")[1])
    except (IndexError, ValueError):
        raise DocctlError(NODE_NOT_FOUND, f"Invalid cell_id format: '{cell_id}'")

    body = doc.element.body
    for block_index, child in enumerate(body):
        if child.tag == qn("w:tbl"):
            from docctl.docx.walker import _make_node_id
            node_id = _make_node_id(child, block_index)
            if node_id[4:12] == hash_prefix:
                rows = child.findall(qn("w:tr"))
                if ri >= len(rows):
                    raise DocctlError(NODE_NOT_FOUND, f"Cell '{cell_id}' row {ri} out of range.")
                cells = rows[ri].findall(qn("w:tc"))
                if ci >= len(cells):
                    raise DocctlError(NODE_NOT_FOUND, f"Cell '{cell_id}' col {ci} out of range.")
                return cells[ci], node_id

    raise DocctlError(NODE_NOT_FOUND, f"Cell '{cell_id}' not found.")
