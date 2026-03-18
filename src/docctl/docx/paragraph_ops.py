"""Paragraph insert / replace / delete / append / prepend."""
from __future__ import annotations

import copy

from docx import Document
from docx.oxml.ns import qn
from lxml import etree

from docctl.docx.walker import walk_blocks, _make_node_id
from docctl.docx.resolver import resolve_node
from docctl.models.node import Node


def _new_para_element(doc: Document, text: str, style: str | None = None):
    """Create a new <w:p> lxml element with text and optional style."""
    from docx.oxml import OxmlElement
    p = OxmlElement("w:p")
    if style:
        pPr = OxmlElement("w:pPr")
        pStyle = OxmlElement("w:pStyle")
        pStyle.set(qn("w:val"), style)
        pPr.append(pStyle)
        p.append(pPr)
    r = OxmlElement("w:r")
    t = OxmlElement("w:t")
    t.text = text
    if text.startswith(" ") or text.endswith(" "):
        t.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
    r.append(t)
    p.append(r)
    return p


def insert_paragraph_after(doc: Document, node_id: str, rev: int, text: str, style: str | None = None) -> dict:
    el, block_index = resolve_node(doc, node_id, rev)
    new_p = _new_para_element(doc, text, style)
    el.addnext(new_p)
    # compute new node_id after insertion
    new_nodes = walk_blocks(doc, rev)
    new_node = next((n for n in new_nodes if n.block_index == block_index + 1), None)
    if new_node:
        return new_node.to_dict()
    return {"text": text}


def replace_paragraph(doc: Document, node_id: str, rev: int, text: str) -> dict:
    from docx.text.paragraph import Paragraph
    el, block_index = resolve_node(doc, node_id, rev)
    para = Paragraph(el, doc)
    # clear all runs
    for run in para.runs:
        run._element.getparent().remove(run._element)
    # remove any remaining r elements
    for r in el.findall(qn("w:r")):
        el.remove(r)
    para.add_run(text)
    nodes = walk_blocks(doc, rev)
    node = next((n for n in nodes if n.block_index == block_index), None)
    return node.to_dict() if node else {"text": text}


def delete_paragraph(doc: Document, node_id: str, rev: int) -> dict:
    el, block_index = resolve_node(doc, node_id, rev)
    el.getparent().remove(el)
    return {"deleted": node_id}


def append_text(doc: Document, node_id: str, rev: int, text: str) -> dict:
    from docx.text.paragraph import Paragraph
    el, block_index = resolve_node(doc, node_id, rev)
    para = Paragraph(el, doc)
    para.add_run(text)
    nodes = walk_blocks(doc, rev)
    node = next((n for n in nodes if n.block_index == block_index), None)
    return node.to_dict() if node else {"text": text}


def prepend_text(doc: Document, node_id: str, rev: int, text: str) -> dict:
    from docx.oxml import OxmlElement
    el, block_index = resolve_node(doc, node_id, rev)
    r = OxmlElement("w:r")
    t = OxmlElement("w:t")
    t.text = text
    if text.startswith(" ") or text.endswith(" "):
        t.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
    r.append(t)
    # insert before first existing run
    first_r = el.find(qn("w:r"))
    if first_r is not None:
        first_r.addprevious(r)
    else:
        el.append(r)
    nodes = walk_blocks(doc, rev)
    node = next((n for n in nodes if n.block_index == block_index), None)
    return node.to_dict() if node else {"text": text}
