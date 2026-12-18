"""Pydantic schemas for resume upload, parsing, and skill detection responses."""

from datetime import datetime

from pydantic import BaseModel

from app.models.resume import Resume


class UploadedResumeMetadata(BaseModel):
    """Summary metadata and extracted candidate profile returned per resume."""

    id: int
    original_filename: str
    stored_filename: str
    file_extension: str
    content_type: str | None = None
    file_size_bytes: int
    upload_status: str
    parse_status: str
    candidate_name: str | None = None
    email: str | None = None
    phone: str | None = None
    education: list[str]
    experience: list[str]
    estimated_experience_years: float | None = None
    skills: list[str]
    skills_by_category: dict[str, list[str]]
    recommended_skills: list[str]
    parse_warnings: list[str]
    parsed_at: datetime | None = None
    created_at: datetime


class ResumeDetailResponse(UploadedResumeMetadata):
    """Full resume details including extracted raw text."""

    raw_text: str | None = None


class ResumeUploadResponse(BaseModel):
    """Response payload for single or multiple resume uploads."""

    status: str
    message: str
    uploaded_count: int
    resumes: list[UploadedResumeMetadata]


class ResumeListResponse(BaseModel):
    """Response payload for listing uploaded resumes."""

    total: int
    resumes: list[UploadedResumeMetadata]


class ResumeDeleteResponse(BaseModel):
    """Response payload after deleting an uploaded resume."""

    status: str
    message: str
    deleted_id: int


def _summary_kwargs(record: Resume) -> dict[str, object]:
    """Map a Resume ORM model to schema-friendly field names."""
    return {
        "id": record.id,
        "original_filename": record.original_filename,
        "stored_filename": record.stored_filename,
        "file_extension": record.file_extension,
        "content_type": record.content_type,
        "file_size_bytes": record.file_size_bytes,
        "upload_status": record.upload_status,
        "parse_status": record.parse_status,
        "candidate_name": record.candidate_name,
        "email": record.email,
        "phone": record.phone,
        "education": record.education_json or [],
        "experience": record.experience_json or [],
        "estimated_experience_years": record.estimated_experience_years,
        "skills": record.skills_json or [],
        "skills_by_category": record.skills_by_category_json or {},
        "recommended_skills": record.recommended_skills_json or [],
        "parse_warnings": record.parse_warnings_json or [],
        "parsed_at": record.parsed_at,
        "created_at": record.created_at,
    }


def resume_to_summary(record: Resume) -> UploadedResumeMetadata:
    """Convert a Resume ORM record into an UploadedResumeMetadata schema."""
    return UploadedResumeMetadata(**_summary_kwargs(record))


def resume_to_detail(record: Resume) -> ResumeDetailResponse:
    """Convert a Resume ORM record into a ResumeDetailResponse schema."""
    return ResumeDetailResponse(**_summary_kwargs(record), raw_text=record.raw_text)
