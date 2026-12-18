"""Tests for Step 3: text extraction, resume parsing, skill detection, and API integration."""

from collections.abc import Generator
from io import BytesIO
from pathlib import Path

from docx import Document
from fastapi.testclient import TestClient
from pypdf import PdfWriter
from pypdf.generic import (
    ArrayObject,
    DecodedStreamObject,
    DictionaryObject,
    NameObject,
    NumberObject,
)
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.config import settings
from app.database import Base, get_db
from app.main import app
from app.services.resume_parser import parse_resume_text
from app.services.skill_extractor import extract_skills
from app.services.text_extractor import extract_text_from_file


def _escape_pdf_text(text: str) -> str:
    """Escape parentheses and backslashes for PDF literal strings."""
    return text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def _make_text_pdf_bytes(lines: list[str]) -> bytes:
    """Create a valid PDF in memory containing extractable text lines."""
    writer = PdfWriter()
    page = writer.add_blank_page(width=612, height=792)

    font_dict = DictionaryObject(
        {
            NameObject("/Type"): NameObject("/Font"),
            NameObject("/Subtype"): NameObject("/Type1"),
            NameObject("/BaseFont"): NameObject("/Helvetica"),
        }
    )
    font_ref = writer._add_object(font_dict)

    resources = DictionaryObject(
        {NameObject("/Font"): DictionaryObject({NameObject("/F1"): font_ref})}
    )
    page[NameObject("/Resources")] = resources

    stream_commands = ["BT", "/F1 11 Tf", "50 740 Td", "14 TL"]
    for index, line in enumerate(lines):
        escaped = _escape_pdf_text(line)
        if index == 0:
            stream_commands.append(f"({escaped}) Tj")
        else:
            stream_commands.append(f"T* ({escaped}) Tj")
    stream_commands.append("ET")

    content_stream = DecodedStreamObject()
    content_stream.set_data("\n".join(stream_commands).encode("latin-1"))
    content_ref = writer._add_object(content_stream)
    page[NameObject("/Contents")] = ArrayObject([content_ref])

    buffer = BytesIO()
    writer.write(buffer)
    return buffer.getvalue()


def _make_rich_docx_bytes() -> bytes:
    """Create a multi-section DOCX resume including a contact header table."""
    doc = Document()
    table = doc.add_table(rows=1, cols=2)
    table.cell(0, 0).text = "Aarav Sharma"
    table.cell(0, 1).text = "aarav.sharma@example.com | +1 (415) 555-0192"

    doc.add_paragraph("Summary")
    doc.add_paragraph("Backend & AI Engineer with 4+ years of experience building APIs.")
    doc.add_paragraph("Experience")
    doc.add_paragraph("Senior Software Engineer - Acme Cloud (2022 - Present)")
    doc.add_paragraph("Built FastAPI microservices with PostgreSQL, Docker, and scikit-learn.")
    doc.add_paragraph("Software Engineer - DataWave (2020 - 2022)")
    doc.add_paragraph("Developed ReactJS dashboards and REST APIs using Python.")
    doc.add_paragraph("Education")
    doc.add_paragraph("B.Tech in Computer Science, State University (2016 - 2020)")
    doc.add_paragraph("Technical Skills")
    doc.add_paragraph("Python, FastAPI, ReactJS, postgres, sklearn, Docker, Git, C++")

    buffer = BytesIO()
    doc.save(buffer)
    return buffer.getvalue()


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Generator[TestClient, None, None]:
    """Provide an isolated TestClient backed by a temporary SQLite DB and upload dir."""
    upload_dir = tmp_path / "uploads"
    upload_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(settings, "UPLOAD_DIR", upload_dir)

    test_db_path = tmp_path / "test_step3.db"
    engine = create_engine(
        f"sqlite:///{test_db_path.as_posix()}",
        connect_args={"check_same_thread": False},
    )
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)

    def override_get_db() -> Generator[Session, None, None]:
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()
        engine.dispose()


def test_extract_text_from_pdf_and_blank_warning(tmp_path: Path) -> None:
    """PDF extractor reads text lines and emits a warning on blank PDFs."""
    text_pdf = tmp_path / "sample.pdf"
    text_pdf.write_bytes(
        _make_text_pdf_bytes(["Maya Lin", "maya.lin@example.com", "Python and FastAPI"])
    )
    result = extract_text_from_file(text_pdf, ".pdf")
    assert "Maya Lin" in result.raw_text
    assert "maya.lin@example.com" in result.raw_text
    assert result.page_count == 1
    assert result.warnings == []

    blank_writer = PdfWriter()
    blank_writer.add_blank_page(width=200, height=200)
    blank_pdf = tmp_path / "blank.pdf"
    with blank_pdf.open("wb") as handle:
        blank_writer.write(handle)

    blank_result = extract_text_from_file(blank_pdf, ".pdf")
    assert blank_result.raw_text == ""
    assert len(blank_result.warnings) == 1


def test_extract_text_from_docx_paragraphs_and_tables(tmp_path: Path) -> None:
    """DOCX extractor captures both table cells and document paragraphs."""
    docx_path = tmp_path / "aarav.docx"
    docx_path.write_bytes(_make_rich_docx_bytes())

    result = extract_text_from_file(docx_path, ".docx")
    assert "Aarav Sharma" in result.raw_text
    assert "aarav.sharma@example.com" in result.raw_text
    assert "B.Tech in Computer Science" in result.raw_text
    assert result.warnings == []


def test_skill_extractor_normalizes_aliases_and_punctuation() -> None:
    """Skill detector normalizes aliases and detects punctuated tech names accurately."""
    sample = (
        "Experienced with ReactJS, sklearn, postgres, Node.js, C++, ASP.NET Core, "
        "CI/CD pipelines, and Docker."
    )
    result = extract_skills(sample)

    expected = {
        "React",
        "scikit-learn",
        "PostgreSQL",
        "Node.js",
        "C++",
        "ASP.NET Core",
        "CI/CD",
        "Docker",
    }
    assert expected.issubset(set(result.skills))
    assert "Databases" in result.skills_by_category
    assert "PostgreSQL" in result.skills_by_category["Databases"]
    assert len(result.recommended_skills) > 0
    assert all(skill not in result.skills for skill in result.recommended_skills)


def test_resume_parser_extracts_profile_sections_and_experience() -> None:
    """Parser extracts name, email, phone, education, experience, and years."""
    resume_text = "\n".join(
        [
            "Elena Vance | Machine Learning Engineer",
            "elena.vance@techmail.org | +1-650-555-0148",
            "Education",
            "M.S. in Artificial Intelligence, Stanford University (2018 - 2020)",
            "Experience",
            "ML Engineer, VisionCorp (2020 - 2024)",
            "Trained PyTorch and scikit-learn NLP classifiers deployed via FastAPI.",
            "Skills",
            "Python, PyTorch, scikit-learn, NLP, FastAPI, Docker, SQL",
        ]
    )
    parsed = parse_resume_text(resume_text)

    assert parsed.candidate_name == "Elena Vance"
    assert parsed.email == "elena.vance@techmail.org"
    assert parsed.phone == "+1-650-555-0148"
    assert any("Stanford University" in entry for entry in parsed.education)
    assert any("VisionCorp" in entry for entry in parsed.experience)
    assert parsed.estimated_experience_years == 4.0
    assert "PyTorch" in parsed.skills
    assert "NLP" in parsed.skills


def test_upload_and_get_resume_returns_parsed_profile_and_skills(client: TestClient) -> None:
    """Uploading a DOCX resume automatically parses profile, skills, and raw text."""
    docx_bytes = _make_rich_docx_bytes()
    docx_mime = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"

    upload_resp = client.post(
        "/api/v1/resumes/upload",
        files=[("files", ("aarav_sharma.docx", docx_bytes, docx_mime))],
    )
    assert upload_resp.status_code == 201
    summary = upload_resp.json()["resumes"][0]
    assert summary["parse_status"] == "parsed"
    assert summary["candidate_name"] == "Aarav Sharma"
    assert summary["email"] == "aarav.sharma@example.com"
    assert summary["phone"] == "+1 (415) 555-0192"
    assert summary["estimated_experience_years"] == 4.0
    assert {"Python", "FastAPI", "React", "PostgreSQL", "scikit-learn", "Docker", "C++"}.issubset(
        set(summary["skills"])
    )

    detail_resp = client.get(f"/api/v1/resumes/{summary['id']}")
    assert detail_resp.status_code == 200
    detail = detail_resp.json()
    assert "Aarav Sharma" in detail["raw_text"]
    assert len(detail["education"]) >= 1
    assert len(detail["experience"]) >= 1

    reparse_resp = client.post(f"/api/v1/resumes/{summary['id']}/reparse")
    assert reparse_resp.status_code == 200
    assert reparse_resp.json()["candidate_name"] == "Aarav Sharma"


def test_upload_text_pdf_parses_candidate_fields(client: TestClient) -> None:
    """Uploading a text-bearing PDF extracts text, candidate info, and skills."""
    pdf_bytes = _make_text_pdf_bytes(
        [
            "Priya Nair",
            "priya.nair@clouddev.io | 9876543210",
            "Education",
            "B.E. Computer Engineering, Mumbai University",
            "Experience",
            "Backend Developer (2021 - 2025)",
            "Skills",
            "Python, Django, AWS, Kubernetes, PostgreSQL",
        ]
    )
    upload_resp = client.post(
        "/api/v1/resumes/upload",
        files=[("files", ("priya_nair.pdf", pdf_bytes, "application/pdf"))],
    )
    assert upload_resp.status_code == 201
    resume = upload_resp.json()["resumes"][0]
    assert resume["parse_status"] == "parsed"
    assert resume["candidate_name"] == "Priya Nair"
    assert resume["email"] == "priya.nair@clouddev.io"
    assert resume["phone"] == "9876543210"
    assert {"Python", "Django", "AWS", "Kubernetes", "PostgreSQL"}.issubset(
        set(resume["skills"])
    )
