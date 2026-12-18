"""Dashboard analytics and summary API endpoint."""

from collections import Counter

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.job import Job
from app.models.match_result import MatchResult
from app.models.resume import Resume
from app.schemas.dashboard import (
    DashboardStatsResponse,
    RecentJobMatchSummary,
    SkillCountItem,
)
from app.schemas.match import CandidateMatchResult

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


@router.get("/stats", response_model=DashboardStatsResponse)
def get_dashboard_stats(db: Session = Depends(get_db)) -> DashboardStatsResponse:
    """Return aggregate resume, job, skill frequency, and ranking metrics."""
    resumes = list(db.scalars(select(Resume)).all())
    jobs = list(db.scalars(select(Job).order_by(Job.created_at.desc(), Job.id.desc())).all())
    match_results = list(
        db.scalars(select(MatchResult).order_by(MatchResult.overall_score.desc())).all()
    )

    parsed_resumes = sum(1 for r in resumes if r.parse_status == "parsed")

    skill_counter: Counter[str] = Counter()
    for resume in resumes:
        for skill in resume.skills_json or []:
            skill_counter[skill] += 1

    top_skills = [
        SkillCountItem(skill=skill, count=count)
        for skill, count in skill_counter.most_common(10)
    ]

    avg_score = (
        round(sum(m.overall_score for m in match_results) / len(match_results), 2)
        if match_results
        else 0.0
    )

    top_candidate: CandidateMatchResult | None = None
    if match_results:
        best = match_results[0]
        resume = best.resume
        top_candidate = CandidateMatchResult(
            rank=best.rank,
            resume_id=best.resume_id,
            candidate_name=resume.candidate_name if resume else None,
            original_filename=resume.original_filename if resume else f"resume_{best.resume_id}",
            email=resume.email if resume else None,
            estimated_experience_years=(
                resume.estimated_experience_years if resume else None
            ),
            match_percentage=best.overall_score,
            skill_match_score=best.skill_match_score,
            text_similarity_score=best.text_similarity_score,
            matched_skills=best.matched_skills_json or [],
            missing_skills=best.missing_skills_json or [],
            extra_skills=best.extra_skills_json or [],
            candidate_skills=(resume.skills_json or []) if resume else [],
            explanation=best.explanation,
        )

    results_by_job: dict[int, list[MatchResult]] = {}
    for item in match_results:
        results_by_job.setdefault(item.job_id, []).append(item)

    recent_matches: list[RecentJobMatchSummary] = []
    for job in jobs[:5]:
        job_matches = results_by_job.get(job.id, [])
        if not job_matches:
            continue
        recent_matches.append(
            RecentJobMatchSummary(
                job_id=job.id,
                job_title=job.title,
                candidates_evaluated=len(job_matches),
                top_score=max(m.overall_score for m in job_matches),
                created_at=job.created_at,
            )
        )

    return DashboardStatsResponse(
        total_resumes=len(resumes),
        parsed_resumes=parsed_resumes,
        total_jobs=len(jobs),
        total_matches_run=len(match_results),
        average_match_percentage=avg_score,
        top_candidate=top_candidate,
        top_skills=top_skills,
        recent_matches=recent_matches,
    )
