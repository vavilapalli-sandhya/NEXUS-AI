"""Pydantic schemas for recruitment dashboard summary metrics."""

from datetime import datetime

from pydantic import BaseModel

from app.schemas.match import CandidateMatchResult


class SkillCountItem(BaseModel):
    """Frequency entry for a skill across uploaded resumes."""

    skill: str
    count: int


class RecentJobMatchSummary(BaseModel):
    """Summary of the latest evaluated job and its top match score."""

    job_id: int
    job_title: str
    candidates_evaluated: int
    top_score: float
    created_at: datetime


class DashboardStatsResponse(BaseModel):
    """Aggregated metrics powering the NEXUS AI dashboard."""

    total_resumes: int
    parsed_resumes: int
    total_jobs: int
    total_matches_run: int
    average_match_percentage: float
    top_candidate: CandidateMatchResult | None = None
    top_skills: list[SkillCountItem]
    recent_matches: list[RecentJobMatchSummary]
