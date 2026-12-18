"""Pydantic request and response schemas package."""

from app.schemas.dashboard import (
    DashboardStatsResponse,
    RecentJobMatchSummary,
    SkillCountItem,
)
from app.schemas.job import (
    JobCreate,
    JobDeleteResponse,
    JobListResponse,
    JobResponse,
    job_to_response,
)
from app.schemas.match import CandidateMatchResult, MatchRequest, MatchResponse
from app.schemas.resume import (
    ResumeDeleteResponse,
    ResumeDetailResponse,
    ResumeListResponse,
    ResumeUploadResponse,
    UploadedResumeMetadata,
    resume_to_detail,
    resume_to_summary,
)

__all__ = [
    "CandidateMatchResult",
    "DashboardStatsResponse",
    "JobCreate",
    "JobDeleteResponse",
    "JobListResponse",
    "JobResponse",
    "MatchRequest",
    "MatchResponse",
    "RecentJobMatchSummary",
    "ResumeDeleteResponse",
    "ResumeDetailResponse",
    "ResumeListResponse",
    "ResumeUploadResponse",
    "SkillCountItem",
    "UploadedResumeMetadata",
    "job_to_response",
    "resume_to_detail",
    "resume_to_summary",
]
