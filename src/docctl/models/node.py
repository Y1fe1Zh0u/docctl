"""Node and Cell dataclasses."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal


@dataclass
class CellSummary:
    cell_id: str
    row: int
    col: int
    text_preview: str
    text_full: str = ""

    def to_dict(self) -> dict:
        return {"cell_id": self.cell_id, "row": self.row, "col": self.col, "text_preview": self.text_preview}


@dataclass
class Run:
    run_id: str
    text: str
    bold: bool | None
    italic: bool | None
    font_size: float | None
    font_color: str | None

    def to_dict(self) -> dict:
        return {
            "run_id": self.run_id,
            "text": self.text,
            "bold": self.bold,
            "italic": self.italic,
            "font_size": self.font_size,
            "font_color": self.font_color,
        }


@dataclass
class Node:
    node_id: str
    display: str
    type: Literal["paragraph", "table"]
    rev: int
    # paragraph fields
    style: str | None = None
    text: str | None = None
    alignment: str | None = None
    runs: list[Run] = field(default_factory=list)
    # table fields
    rows: int | None = None
    cols: int | None = None
    cells: list[CellSummary] = field(default_factory=list)
    # path
    block_index: int = 0

    def to_dict(self) -> dict:
        d: dict = {
            "node_id": self.node_id,
            "display": self.display,
            "type": self.type,
            "rev": self.rev,
            "path": {"block_index": self.block_index},
        }
        if self.type == "paragraph":
            d["style"] = self.style
            d["text"] = self.text
            if self.alignment is not None:
                d["alignment"] = self.alignment
            if self.runs:
                d["runs"] = [r.to_dict() for r in self.runs]
        else:
            d["rows"] = self.rows
            d["cols"] = self.cols
            d["cells"] = [c.to_dict() for c in self.cells]
        return d


@dataclass
class Cell:
    cell_id: str
    table_node_id: str
    row: int
    col: int
    text: str
    paragraphs: list[Node] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "cell_id": self.cell_id,
            "table_node_id": self.table_node_id,
            "row": self.row,
            "col": self.col,
            "text": self.text,
            "paragraphs": [p.to_dict() for p in self.paragraphs],
        }
