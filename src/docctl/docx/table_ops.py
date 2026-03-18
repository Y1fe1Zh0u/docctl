"""Table operations — set cell text, add row."""
from __future__ import annotations

import copy

from docx import Document
from docx.oxml.ns import qn

from docctl.docx.resolver import resolve_node
from docctl.docx.walker import walk_blocks, _cell_id
from docctl.errors import DocctlError, INDEX_OUT_OF_RANGE


def set_cell_text(doc: Document, table_node_id: str, rev: int, row: int, col: int, text: str) -> dict:
    el, block_index = resolve_node(doc, table_node_id, rev)
    rows = el.findall(qn("w:tr"))
    if row >= len(rows) or row < 0:
        raise DocctlError(INDEX_OUT_OF_RANGE, f"Row {row} out of range (table has {len(rows)} rows).")
    cells = rows[row].findall(qn("w:tc"))
    if col >= len(cells) or col < 0:
        raise DocctlError(INDEX_OUT_OF_RANGE, f"Col {col} out of range (row has {len(cells)} cols).")

    cell_el = cells[col]
    # clear existing paragraphs
    for p in cell_el.findall(qn("w:p")):
        cell_el.remove(p)
    # add new paragraph with text
    from docx.oxml import OxmlElement
    p = OxmlElement("w:p")
    r = OxmlElement("w:r")
    t = OxmlElement("w:t")
    t.text = text
    r.append(t)
    p.append(r)
    cell_el.append(p)

    # build cell_id
    node_id = table_node_id
    hash_prefix = node_id[4:12]
    cid = _cell_id(hash_prefix, row, col)
    return {"cell_id": cid, "row": row, "col": col, "text": text}


def add_row_after(doc: Document, table_node_id: str, rev: int, after_row: int) -> dict:
    el, block_index = resolve_node(doc, table_node_id, rev)
    rows = el.findall(qn("w:tr"))
    if after_row >= len(rows) or after_row < 0:
        raise DocctlError(INDEX_OUT_OF_RANGE, f"Row {after_row} out of range (table has {len(rows)} rows).")

    # copy the target row's structure as template
    template_row = copy.deepcopy(rows[after_row])
    # clear text in all cells of new row
    for tc in template_row.findall(qn("w:tc")):
        for p in tc.findall(qn("w:p")):
            for r in p.findall(qn("w:r")):
                p.remove(r)

    # insert after target row
    rows[after_row].addnext(template_row)

    nodes = walk_blocks(doc, rev)
    node = next((n for n in nodes if n.block_index == block_index), None)
    new_row_count = node.rows + 1 if node else len(rows) + 1
    return {"table_node_id": table_node_id, "inserted_after_row": after_row, "new_row_count": new_row_count}
