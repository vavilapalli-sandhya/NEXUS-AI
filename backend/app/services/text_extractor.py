"""Text extraction utilities for PDF and DOCX resume files."""

from dataclasses import dataclass, field
from pathlib import Path
import re

from docx import Document
from docx.oxml.table import CT_Tbl
from docx.oxml.text.paragraph import CT_P
from docx.table import Table
from docx.text.paragraph import Paragraph
from pypdf import PdfReader


@dataclass(frozen=True)
class ExtractionResult:
    """Extracted plain text along with page count and non-fatal warnings."""

    raw_text: str
    page_count: int | None = None
    warnings: list[str] = field(default_factory=list)


def clean_extracted_text(text: str) -> str:
    """Normalize line endings and whitespace while preserving line structure."""
    if not text:
        return ""

    normalized = text.replace("\x00", "").replace("\r\n", "\n").replace("\r", "\n")
    cleaned_lines: list[str] = []
    for line in normalized.split("\n"):
        compact_line = re.sub(r"[ \t\u00a0]+", " ", line).strip()
        cleaned_lines.append(compact_line)

    joined = "\n".join(cleaned_lines)
    joined = re.sub(r"\n{3,}", "\n\n", joined)
    return joined.strip()


def extract_text_from_pdf(file_path: Path) -> ExtractionResult:
    """Extract readable text from all pages of a PDF resume."""
    warnings: list[str] = []
    try:
        reader = PdfReader(str(file_path))
    except Exception as exc:
        return ExtractionResult(
            raw_text="",
            page_count=None,
            warnings=[f"Failed to read PDF file: {exc}"],
        )

    if reader.is_encrypted:
        try:
            decrypt_status = reader.decrypt("")
        except Exception:
            decrypt_status = 0
        if not decrypt_status:
            return ExtractionResult(
                raw_text="",
                page_count=len(reader.pages),
                warnings=["PDF is password-protected and cannot be parsed."],
            )

    pages_text: list[str] = []
    for index, page in enumerate(reader.pages, start=1):
        try:
            page_text = page.extract_text() or ""
            if page_text.strip():
                pages_text.append(page_text)
        except Exception as exc:
            warnings.append(f"Could not extract text from PDF page {index}: {exc}")

    raw_text = clean_extracted_text("\n".join(pages_text))
    if not raw_text and not warnings:
        warnings.append(
            "No extractable text found in PDF; the document may be blank or scanned."
        )

    return ExtractionResult(
        raw_text=raw_text,
        page_count=len(reader.pages),
        warnings=warnings,
    )


def extract_text_from_docx(file_path: Path) -> ExtractionResult:
    """Extract readable text from paragraphs and tables of a DOCX resume."""
    try:
        document = Document(str(file_path))
    except Exception as exc:
        return ExtractionResult(
            raw_text="",
            page_count=None,
            warnings=[f"Failed to read DOCX file: {exc}"],
        )

    blocks: list[str] = []
    # Walk document body elements in visual order so header tables precede body paragraphs.
    for child in document.element.body.iterchildren():
        if isinstance(child, CT_P):
            text = Paragraph(child, document).text.strip()
            if text:
                blocks.append(text)
        elif isinstance(child, CT_Tbl):
            table = Table(child, document)
            for row in table.rows:
                seen_row_cells: list[str] = []
                for cell in row.cells:
                    cell_text = " ".join(
                        p.text.strip() for p in cell.paragraphs if p.text.strip()
                    )
                    if cell_text and cell_text not in seen_row_cells:
                        seen_row_cells.append(cell_text)
                if seen_row_cells:
                    blocks.append(" | ".join(seen_row_cells))

    raw_text = clean_extracted_text("\n".join(blocks))
    warnings: list[str] = []
    if not raw_text:
        warnings.append("No extractable text found in DOCX document.")

    return ExtractionResult(
        raw_text=raw_text,
        page_count=None,
        warnings=warnings,
    )


def extract_text_from_file(file_path: Path, file_extension: str) -> ExtractionResult:
    """Dispatch text extraction based on the validated resume extension."""
    ext = file_extension.lower()
    if ext == ".pdf":
        return extract_text_from_pdf(file_path)
    if ext == ".docx":
        return extract_text_from_docx(file_path)

    return ExtractionResult(
        raw_text="",
        page_count=None,
        warnings=[f"Unsupported file extension '{file_extension}' for text extraction."],
    )
