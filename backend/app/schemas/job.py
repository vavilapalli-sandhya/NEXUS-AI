"""Pydantic schemas for job descriptions and extracted requirements."""

from datetime import datetime

from pydantic import BaseModel, Field, field_validator

from app.models.job import Job


class JobCreate(BaseModel):
    """Payload to create and analyze a target job description."""

    title: str = Field(default="Target Role", min_length=1, max_length=255)
    description: str = Field(..., min_length=1, description="Full job description text")
    required_skills: list[str] | None = Field(
        default=None,
        description="Optional explicit skills to include alongside extracted job skills",
    )

    @field_validator("title")
    @classmethod
    def clean_title(cls, value: str) -> str:
        """Normalize job title and fallback if only whitespace is provided."""
        cleaned = value.strip()
        return cleaned or "Target Role"

    @field_validator("description")
    @classmethod
    def require_non_empty_description(cls, value: str) -> str:
        """Reject empty or whitespace-only job descriptions."""
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Job description cannot be empty.")
        return cleaned


class JobResponse(BaseModel):
    """Serialized representation of a stored job description."""

    id: int
    title: str
    description: str
    required_skills: list[str]
    created_at: datetime


class JobListResponse(BaseModel):
    """Paginated/complete list of saved job descriptions."""

    total: int
    jobs: list[JobResponse]


class JobDeleteResponse(BaseModel):
    """Confirmation payload after deleting a job."""

    status: str
    message: str
    deleted_id: int


def job_to_response(record: Job) -> JobResponse:
    """Convert a Job ORM model into a JobResponse schema."""
    return JobResponse(
        id=record.id,
        title=record.title,
        description=record.description,
        required_skills=record.required_skills_json or [],
        created_at=record.created_at,
    )
