"""Pydantic schemas for job matching and candidate ranking endpoints."""

from pydantic import BaseModel, Field, model_validator

from app.schemas.job import JobResponse


class MatchRequest(BaseModel):
    """Request payload to match candidates against an existing or newly submitted job."""

    job_id: int | None = Field(default=None, description="Existing job ID to evaluate against")
    title: str | None = Field(default=None, max_length=255)
    description: str | None = Field(default=None, description="Job description text")
    required_skills: list[str] | None = Field(
        default=None,
        description="Optional explicit skills to merge with skills extracted from description",
    )
    resume_ids: list[int] | None = Field(
        default=None,
        description="Optional list of resume IDs to rank; defaults to all resumes",
    )
    save_job: bool = Field(
        default=True,
        description="Whether to persist inline job descriptions and match rankings",
    )

    @model_validator(mode="after")
    def validate_job_source(self) -> "MatchRequest":
        """Ensure either a valid job_id or a non-empty description is provided."""
        if self.job_id is None:
            if self.description is None or not self.description.strip():
                raise ValueError("Job description cannot be empty when job_id is not provided.")
            self.description = self.description.strip()
        if self.title is not None:
            self.title = self.title.strip() or None
        return self


class CandidateMatchResult(BaseModel):
    """Ranked evaluation breakdown for a single candidate resume."""

    rank: int
    resume_id: int
    candidate_name: str | None = None
    original_filename: str
    email: str | None = None
    estimated_experience_years: float | None = None
    match_percentage: float
    skill_match_score: float
    text_similarity_score: float
    matched_skills: list[str]
    missing_skills: list[str]
    extra_skills: list[str]
    candidate_skills: list[str]
    explanation: str


class MatchResponse(BaseModel):
    """Complete job matching and candidate ranking response."""

    status: str
    message: str
    job: JobResponse
    total_candidates: int
    scoring_weights: dict[str, float]
    rankings: list[CandidateMatchResult]
