"""Document load/save helpers."""
from pathlib import Path

from docx import Document
from docx.opc.exceptions import PackageNotFoundError

from docctl.errors import DocctlError, INVALID_DOCX


def load_document(working_path: str | Path) -> Document:
    try:
        return Document(str(working_path))
    except (PackageNotFoundError, Exception) as e:
        raise DocctlError(INVALID_DOCX, f"Cannot open docx: {e}")


def save_document(doc: Document, working_path: str | Path) -> None:
    doc.save(str(working_path))
