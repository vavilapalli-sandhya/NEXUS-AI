"""Tests for Step 4: job matching, skill gap detection, ranking, and dashboard stats."""

from collections.abc import Generator
from io import BytesIO
from pathlib import Path

from docx import Document
from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.config import settings
from app.database import Base, get_db
from app.main import app


def _make_docx_bytes(lines: list[str]) -> bytes:
    """Create a valid DOCX resume in memory from a list of text lines."""
    doc = Document()
    for line in lines:
        doc.add_paragraph(line)
    buffer = BytesIO()
    doc.save(buffer)
    return buffer.getvalue()


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Generator[TestClient, None, None]:
    """Provide an isolated TestClient backed by a temporary SQLite DB and upload dir."""
    upload_dir = tmp_path / "uploads"
    upload_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(settings, "UPLOAD_DIR", upload_dir)

    test_db_path = tmp_path / "test_step4.db"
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


def _upload_sample_candidates(client: TestClient) -> list[int]:
    """Upload three varied candidate resumes (high, medium, and zero-skill match)."""
    docx_mime = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"

    strong_resume = _make_docx_bytes(
        [
            "Ananya Rao",
            "ananya.rao@example.com | +1-415-555-0101",
            "Experience",
            "Senior Backend AI Engineer (2020 - Present)",
            "Built FastAPI microservices with Python, PostgreSQL, Docker, scikit-learn, and AWS.",
            "Skills",
            "Python, FastAPI, PostgreSQL, Docker, scikit-learn, NLP, AWS, Git",
        ]
    )
    partial_resume = _make_docx_bytes(
        [
            "Rohan Mehta",
            "rohan.mehta@example.com | +1-415-555-0102",
            "Experience",
            "Frontend & Python Developer (2022 - Present)",
            "Built React interfaces and Python scripts with SQLite.",
            "Skills",
            "Python, React, JavaScript, HTML5, CSS3, SQLite",
        ]
    )
    no_skills_resume = _make_docx_bytes(
        [
            "Samira Patel",
            "samira.patel@example.com",
            "Experience",
            "Office Coordinator and Event Planner (2019 - 2024)",
            "Managed vendor logistics, catering schedules, and travel bookings.",
        ]
    )

    resp = client.post(
        "/api/v1/resumes/upload",
        files=[
            ("files", ("ananya_strong.docx", strong_resume, docx_mime)),
            ("files", ("rohan_partial.docx", partial_resume, docx_mime)),
            ("files", ("samira_noskills.docx", no_skills_resume, docx_mime)),
        ],
    )
    assert resp.status_code == 201
    return [item["id"] for item in resp.json()["resumes"]]


def test_match_ranks_high_medium_and_no_skill_candidates_accurately(
    client: TestClient,
) -> None:
    """High-match, partial-match, and zero-skill resumes are scored and ranked in order."""
    _upload_sample_candidates(client)

    job_payload = {
        "title": "Senior Python AI Backend Engineer",
        "description": (
            "We are hiring a backend engineer proficient in Python, FastAPI, PostgreSQL, "
            "Docker, scikit-learn, and Kubernetes to build NLP microservices on AWS."
        ),
    }

    response = client.post("/api/v1/match", json=job_payload)
    assert response.status_code == 200
    data = response.json()

    assert data["status"] == "success"
    assert data["total_candidates"] == 3
    assert set(data["job"]["required_skills"]) == {
        "Python",
        "FastAPI",
        "PostgreSQL",
        "Docker",
        "scikit-learn",
        "Kubernetes",
        "NLP",
        "AWS",
        "Microservices",
    }

    rankings = data["rankings"]
    assert [r["rank"] for r in rankings] == [1, 2, 3]
    assert rankings[0]["candidate_name"] == "Ananya Rao"
    assert rankings[1]["candidate_name"] == "Rohan Mehta"
    assert rankings[2]["candidate_name"] == "Samira Patel"

    # High-match candidate has highest score and only Kubernetes missing.
    top = rankings[0]
    assert top["match_percentage"] > rankings[1]["match_percentage"]
    assert rankings[1]["match_percentage"] > rankings[2]["match_percentage"]
    assert "Python" in top["matched_skills"]
    assert "FastAPI" in top["matched_skills"]
    assert "Kubernetes" in top["missing_skills"]
    assert "Git" in top["extra_skills"]
    assert "Matched" in top["explanation"]

    # Partial candidate shows clear missing skills.
    middle = rankings[1]
    assert middle["matched_skills"] == ["Python"]
    assert {"FastAPI", "PostgreSQL", "Docker", "scikit-learn", "Kubernetes"}.issubset(
        set(middle["missing_skills"])
    )

    # Candidate with no detected tech skills still evaluates safely with 0% skill match.
    lowest = rankings[2]
    assert lowest["skill_match_score"] == 0.0
    assert lowest["matched_skills"] == []
    assert len(lowest["missing_skills"]) == len(data["job"]["required_skills"])
    assert "no detected resume skills" in lowest["explanation"].lower()


def test_empty_job_description_is_rejected(client: TestClient) -> None:
    """Empty or whitespace-only job descriptions must fail validation cleanly."""
    job_resp = client.post(
        "/api/v1/jobs",
        json={"title": "Empty Role", "description": "   \n  "},
    )
    assert job_resp.status_code == 422

    match_resp = client.post(
        "/api/v1/match",
        json={"title": "Empty Role", "description": ""},
    )
    assert match_resp.status_code == 422


def test_saved_job_crud_and_stored_rankings_endpoint(client: TestClient) -> None:
    """Jobs can be created, matched by job_id, retrieved with rankings, and deleted."""
    resume_ids = _upload_sample_candidates(client)

    create_resp = client.post(
        "/api/v1/jobs",
        json={
            "title": "Frontend Developer",
            "description": "Looking for React, JavaScript, HTML5, and CSS3 expertise.",
        },
    )
    assert create_resp.status_code == 201
    job_id = create_resp.json()["id"]
    assert set(create_resp.json()["required_skills"]) == {
        "React",
        "JavaScript",
        "HTML5",
        "CSS3",
    }

    list_resp = client.get("/api/v1/jobs")
    assert list_resp.status_code == 200
    assert list_resp.json()["total"] == 1

    match_resp = client.post(
        "/api/v1/match",
        json={"job_id": job_id, "resume_ids": resume_ids[:2]},
    )
    assert match_resp.status_code == 200
    rankings = match_resp.json()["rankings"]
    assert len(rankings) == 2
    assert rankings[0]["candidate_name"] == "Rohan Mehta"
    assert rankings[0]["skill_match_score"] == 100.0

    stored_resp = client.get(f"/api/v1/match/jobs/{job_id}")
    assert stored_resp.status_code == 200
    assert stored_resp.json()["total_candidates"] == 2
    assert stored_resp.json()["rankings"][0]["candidate_name"] == "Rohan Mehta"

    del_resp = client.delete(f"/api/v1/jobs/{job_id}")
    assert del_resp.status_code == 200
    assert client.get(f"/api/v1/jobs/{job_id}").status_code == 404


def test_job_without_taxonomy_skills_falls_back_to_text_similarity(
    client: TestClient,
) -> None:
    """Jobs without recognized taxonomy skills rank purely by TF-IDF similarity."""
    _upload_sample_candidates(client)

    resp = client.post(
        "/api/v1/match",
        json={
            "title": "Operations Coordinator",
            "description": "Coordinate vendor logistics, catering schedules, and travel bookings.",
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["job"]["required_skills"] == []
    assert data["scoring_weights"] == {"skill_match": 0.0, "text_similarity": 1.0}
    assert data["rankings"][0]["candidate_name"] == "Samira Patel"
    assert data["rankings"][0]["match_percentage"] > 0.0


def test_match_with_no_uploaded_resumes_and_dashboard_stats(client: TestClient) -> None:
    """Matching with zero resumes returns empty rankings cleanly; dashboard aggregates stats."""
    empty_match = client.post(
        "/api/v1/match",
        json={"title": "Data Scientist", "description": "Python and scikit-learn required."},
    )
    assert empty_match.status_code == 200
    assert empty_match.json()["total_candidates"] == 0
    assert empty_match.json()["rankings"] == []

    # Upload resumes and run a match to verify dashboard metrics.
    _upload_sample_candidates(client)
    client.post(
        "/api/v1/match",
        json={"title": "Backend AI Engineer", "description": "Python, FastAPI, Docker, AWS."},
    )

    stats_resp = client.get("/api/v1/dashboard/stats")
    assert stats_resp.status_code == 200
    stats = stats_resp.json()
    assert stats["total_resumes"] == 3
    assert stats["parsed_resumes"] == 3
    assert stats["total_jobs"] == 2
    assert stats["total_matches_run"] == 3
    assert stats["top_candidate"]["candidate_name"] == "Ananya Rao"
    assert len(stats["top_skills"]) > 0
    assert len(stats["recent_matches"]) == 1
