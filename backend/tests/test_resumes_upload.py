"""Tests for Step 2: PDF/DOCX resume upload, validation, safe storage, and CRUD."""

from collections.abc import Generator
from io import BytesIO
from pathlib import Path

from docx import Document
from fastapi.testclient import TestClient
from pypdf import PdfWriter
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.config import settings
from app.database import Base, get_db
from app.main import app


def _make_pdf_bytes() -> bytes:
    """Create minimal valid PDF binary content in memory."""
    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    buffer = BytesIO()
    writer.write(buffer)
    return buffer.getvalue()


def _make_docx_bytes(text: str = "Jane Doe\nPython Developer") -> bytes:
    """Create minimal valid DOCX binary content in memory."""
    doc = Document()
    doc.add_paragraph(text)
    buffer = BytesIO()
    doc.save(buffer)
    return buffer.getvalue()


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Generator[TestClient, None, None]:
    """Provide an isolated TestClient backed by a temporary SQLite DB and upload dir."""
    upload_dir = tmp_path / "uploads"
    upload_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(settings, "UPLOAD_DIR", upload_dir)

    test_db_path = tmp_path / "test_nexus.db"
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


def test_upload_single_pdf_resume(client: TestClient) -> None:
    """Uploading a valid PDF resume stores the file and returns metadata."""
    pdf_bytes = _make_pdf_bytes()
    response = client.post(
        "/api/v1/resumes/upload",
        files=[("files", ("alice_resume.pdf", pdf_bytes, "application/pdf"))],
    )

    assert response.status_code == 201
    payload = response.json()
    assert payload["status"] == "success"
    assert payload["uploaded_count"] == 1
    resume = payload["resumes"][0]
    assert resume["original_filename"] == "alice_resume.pdf"
    assert resume["file_extension"] == ".pdf"
    assert resume["file_size_bytes"] == len(pdf_bytes)
    assert resume["upload_status"] == "uploaded"
    assert (settings.UPLOAD_DIR / resume["stored_filename"]).is_file()


def test_upload_single_docx_resume(client: TestClient) -> None:
    """Uploading a valid DOCX resume stores the file and returns metadata."""
    docx_bytes = _make_docx_bytes()
    docx_mime = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    response = client.post(
        "/api/v1/resumes/upload",
        files=[("files", ("charlie_resume.docx", docx_bytes, docx_mime))],
    )

    assert response.status_code == 201
    payload = response.json()
    assert payload["status"] == "success"
    assert payload["uploaded_count"] == 1
    resume = payload["resumes"][0]
    assert resume["original_filename"] == "charlie_resume.docx"
    assert resume["file_extension"] == ".docx"
    assert resume["file_size_bytes"] == len(docx_bytes)
    assert resume["upload_status"] == "uploaded"
    assert (settings.UPLOAD_DIR / resume["stored_filename"]).is_file()


def test_upload_multiple_resumes_and_avoid_duplicate_overwrite(client: TestClient) -> None:
    """Uploading multiple files (PDF + DOCX) and duplicate names keeps distinct stored files."""
    pdf_bytes = _make_pdf_bytes()
    docx_bytes = _make_docx_bytes()
    docx_mime = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"

    response = client.post(
        "/api/v1/resumes/upload",
        files=[
            ("files", ("candidate.pdf", pdf_bytes, "application/pdf")),
            ("files", ("candidate.docx", docx_bytes, docx_mime)),
            ("files", ("candidate.pdf", pdf_bytes, "application/pdf")),
        ],
    )

    assert response.status_code == 201
    payload = response.json()
    assert payload["uploaded_count"] == 3
    stored_names = [item["stored_filename"] for item in payload["resumes"]]
    assert len(set(stored_names)) == 3
    for stored_name in stored_names:
        assert (settings.UPLOAD_DIR / stored_name).is_file()


def test_upload_sanitizes_unsafe_filename(client: TestClient) -> None:
    """Path traversal and unsafe characters in filenames are neutralized."""
    pdf_bytes = _make_pdf_bytes()
    response = client.post(
        "/api/v1/resumes/upload",
        files=[("files", ("../../evil<script>resume?.pdf", pdf_bytes, "application/pdf"))],
    )

    assert response.status_code == 201
    resume = response.json()["resumes"][0]
    stored_path = (settings.UPLOAD_DIR / resume["stored_filename"]).resolve()
    assert stored_path.parent == settings.UPLOAD_DIR.resolve()
    assert "<" not in resume["stored_filename"]
    assert ".." not in resume["stored_filename"]


def test_reject_unsupported_file_extension(client: TestClient) -> None:
    """Non-PDF/DOCX files such as .txt must be rejected with 400."""
    response = client.post(
        "/api/v1/resumes/upload",
        files=[("files", ("notes.txt", b"Plain text resume", "text/plain"))],
    )

    assert response.status_code == 400
    assert "Unsupported file format" in response.json()["detail"]
    assert list(settings.UPLOAD_DIR.iterdir()) == []


def test_reject_spoofed_pdf_signature(client: TestClient) -> None:
    """Files with a .pdf extension but non-PDF content must be rejected with 400."""
    response = client.post(
        "/api/v1/resumes/upload",
        files=[("files", ("spoofed.pdf", b"Not actually a PDF", "application/pdf"))],
    )

    assert response.status_code == 400
    assert "does not match a valid .PDF file structure" in response.json()["detail"]


def test_reject_empty_file(client: TestClient) -> None:
    """Zero-byte files must be rejected with 400."""
    response = client.post(
        "/api/v1/resumes/upload",
        files=[("files", ("empty.pdf", b"", "application/pdf"))],
    )

    assert response.status_code == 400
    assert "empty" in response.json()["detail"].lower()


def test_reject_oversized_file(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    """Files exceeding MAX_FILE_SIZE_MB must be rejected with 413."""
    monkeypatch.setattr(settings, "MAX_FILE_SIZE_MB", 1)
    oversized_pdf = _make_pdf_bytes() + (b"0" * (1024 * 1024 + 100))

    response = client.post(
        "/api/v1/resumes/upload",
        files=[("files", ("huge_resume.pdf", oversized_pdf, "application/pdf"))],
    )

    assert response.status_code == 413
    assert "exceeds the maximum allowed size" in response.json()["detail"]
    assert list(settings.UPLOAD_DIR.iterdir()) == []


def test_list_get_and_delete_resume(client: TestClient) -> None:
    """Uploaded resumes can be listed, retrieved by ID, and deleted safely."""
    docx_bytes = _make_docx_bytes()
    docx_mime = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"

    upload_resp = client.post(
        "/api/v1/resumes/upload",
        files=[("files", ("bob_cv.docx", docx_bytes, docx_mime))],
    )
    resume_id = upload_resp.json()["resumes"][0]["id"]
    stored_filename = upload_resp.json()["resumes"][0]["stored_filename"]

    list_resp = client.get("/api/v1/resumes")
    assert list_resp.status_code == 200
    assert list_resp.json()["total"] == 1

    get_resp = client.get(f"/api/v1/resumes/{resume_id}")
    assert get_resp.status_code == 200
    assert get_resp.json()["original_filename"] == "bob_cv.docx"

    del_resp = client.delete(f"/api/v1/resumes/{resume_id}")
    assert del_resp.status_code == 200
    assert del_resp.json()["deleted_id"] == resume_id
    assert not (settings.UPLOAD_DIR / stored_filename).exists()

    missing_resp = client.get(f"/api/v1/resumes/{resume_id}")
    assert missing_resp.status_code == 404
