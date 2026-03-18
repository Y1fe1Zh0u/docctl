"""Create test fixture .docx files."""
from pathlib import Path
from docx import Document
from docx.shared import Pt
from docx.enum.text import WD_ALIGN_PARAGRAPH

fixtures = Path(__file__).parent


def create_simple_paragraphs():
    doc = Document()
    for i in range(10):
        doc.add_paragraph(f"Paragraph {i} content here.")
    doc.save(str(fixtures / "simple_paragraphs.docx"))


def create_headings_and_body():
    doc = Document()
    doc.add_heading("Heading One", level=1)
    doc.add_paragraph("Body paragraph under heading one.")
    doc.add_heading("Heading Two", level=2)
    doc.add_paragraph("Body paragraph under heading two.")
    doc.add_heading("Heading Three", level=3)
    doc.add_paragraph("Body paragraph under heading three.")
    doc.add_paragraph("Another normal paragraph.")
    doc.save(str(fixtures / "headings_and_body.docx"))


def create_mixed_runs():
    doc = Document()
    p = doc.add_paragraph()
    p.add_run("Normal text. ")
    r = p.add_run("Bold text.")
    r.bold = True
    p2 = doc.add_paragraph()
    p2.add_run("Italic text.")
    p2.runs[0].italic = True
    doc.save(str(fixtures / "mixed_runs.docx"))


def create_simple_table():
    doc = Document()
    doc.add_paragraph("Before table.")
    table = doc.add_table(rows=3, cols=4)
    headers = ["Name", "Q1", "Q2", "Q3"]
    for i, h in enumerate(headers):
        table.rows[0].cells[i].text = h
    table.rows[1].cells[0].text = "Metric A"
    table.rows[1].cells[1].text = "100"
    table.rows[1].cells[2].text = "200"
    table.rows[1].cells[3].text = "300"
    table.rows[2].cells[0].text = "Metric B"
    table.rows[2].cells[1].text = "99.8%"
    doc.add_paragraph("After table.")
    doc.save(str(fixtures / "simple_table.docx"))


if __name__ == "__main__":
    create_simple_paragraphs()
    create_headings_and_body()
    create_mixed_runs()
    create_simple_table()
    print("Fixtures created.")
