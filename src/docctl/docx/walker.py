"""Walk document body blocks and generate Node list."""
from __future__ import annotations

import hashlib

from docx import Document
from docx.oxml.ns import qn
from lxml import etree

from docctl.models.node import CellSummary, Node


def _make_node_id(element, block_index: int) -> str:
    xml = etree.tostring(element, encoding="unicode")
    h = hashlib.sha256(f"{xml}:{block_index}".encode()).hexdigest()[:12]
    return f"blk_{h}"


def _para_text(element) -> str:
    return "".join(t.text or "" for t in element.iter(qn("w:t")))


def _cell_id(table_hash_prefix: str, row: int, col: int) -> str:
    return f"cell_{table_hash_prefix}_r{row}c{col}"


def walk_blocks(doc: Document, rev: int) -> list[Node]:
    body = doc.element.body
    nodes: list[Node] = []
    para_counter = 0
    table_counter = 0

    for block_index, child in enumerate(body):
        tag = child.tag

        if tag == qn("w:p"):
            node_id = _make_node_id(child, block_index)
            style_el = child.find(f".//{qn('w:pStyle')}")
            style = style_el.get(qn("w:val")) if style_el is not None else "Normal"
            text = _para_text(child)
            nodes.append(Node(
                node_id=node_id,
                display=f"p:{para_counter}",
                type="paragraph",
                rev=rev,
                style=style,
                text=text,
                block_index=block_index,
            ))
            para_counter += 1

        elif tag == qn("w:tbl"):
            node_id = _make_node_id(child, block_index)
            hash_prefix = node_id[4:12]  # strip "blk_", take 8 chars
            rows_els = child.findall(qn("w:tr"))
            row_count = len(rows_els)
            col_count = max((len(r.findall(qn("w:tc"))) for r in rows_els), default=0)

            cell_summaries: list[CellSummary] = []
            for ri, row_el in enumerate(rows_els):
                for ci, cell_el in enumerate(row_el.findall(qn("w:tc"))):
                    cid = _cell_id(hash_prefix, ri, ci)
                    full_text = _para_text(cell_el)
                    cell_summaries.append(CellSummary(cell_id=cid, row=ri, col=ci, text_preview=full_text[:50], text_full=full_text))

            nodes.append(Node(
                node_id=node_id,
                display=f"t:{table_counter}",
                type="table",
                rev=rev,
                rows=row_count,
                cols=col_count,
                cells=cell_summaries,
                block_index=block_index,
            ))
            table_counter += 1

    return nodes
