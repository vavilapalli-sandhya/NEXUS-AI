"""Job matching and candidate ranking API endpoints."""

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.database import get_db
from app.models.job import Job
from app.models.match_result import MatchResult
from app.models.resume import Resume
from app.schemas.job import JobResponse, job_to_response
from app.schemas.match import CandidateMatchResult, MatchRequest, MatchResponse
from app.services.matcher import (
    DEFAULT_SKILL_WEIGHT,
    DEFAULT_TEXT_WEIGHT,
    evaluate_and_rank_candidates,
    extract_job_required_skills,
)

router = APIRouter(prefix="/match", tags=["Matching"])


def _ranked_to_schema(ranked_item) -> CandidateMatchResult:
    """Convert an internal RankedCandidate dataclass into an API schema."""

    return CandidateMatchResult(
        rank=ranked_item.rank,
        resume_id=ranked_item.resume_id,
        candidate_name=ranked_item.candidate_name,
        original_filename=ranked_item.original_filename,
        email=ranked_item.email,
        estimated_experience_years=ranked_item.estimated_experience_years,
        match_percentage=ranked_item.match_percentage,
        skill_match_score=ranked_item.skill_match_score,
        text_similarity_score=ranked_item.text_similarity_score,
        matched_skills=ranked_item.matched_skills,
        missing_skills=ranked_item.missing_skills,
        extra_skills=ranked_item.extra_skills,
        candidate_skills=ranked_item.candidate_skills,
        explanation=ranked_item.explanation,
    )


@router.post("", response_model=MatchResponse)
def match_candidates_to_job(
    payload: MatchRequest,
    db: Session = Depends(get_db),
    user_id: str = Depends(get_current_user),
) -> MatchResponse:
    """Evaluate and rank only the authenticated user's resumes."""

    job_record: Job | None = None

    # 1. Verify job ownership or create a new job.
    if payload.job_id is not None:

        job_record = db.scalar(
            select(Job).where(
                Job.id == payload.job_id,
                Job.user_id == user_id,
            )
        )

        if not job_record:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Job with id {payload.job_id} was not found.",
            )

        job_title = job_record.title
        job_description = job_record.description

        required_skills = (
            extract_job_required_skills(
                job_description,
                payload.required_skills,
            )
            if payload.required_skills
            else list(job_record.required_skills_json or [])
        )

    else:
        job_title = payload.title or "Target Role"
        job_description = payload.description or ""

        required_skills = extract_job_required_skills(
            job_description,
            explicit_skills=payload.required_skills,
        )

        if payload.save_job:
            job_record = Job(
                user_id=user_id,
                title=job_title,
                description=job_description,
                required_skills_json=required_skills,
            )

            db.add(job_record)
            db.flush()

    # 2. Retrieve only resumes belonging to this user.
    if payload.resume_ids is not None:

        if not payload.resume_ids:
            resumes: list[Resume] = []

        else:
            resumes = list(
                db.scalars(
                    select(Resume).where(
                        Resume.id.in_(payload.resume_ids),
                        Resume.user_id == user_id,
                    )
                ).all()
            )

            found_ids = {resume.id for resume in resumes}

            missing_ids = [
                resume_id
                for resume_id in payload.resume_ids
                if resume_id not in found_ids
            ]

            if missing_ids:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="One or more resumes were not found.",
                )

    else:
        resumes = list(
            db.scalars(
                select(Resume)
                .where(Resume.user_id == user_id)
                .order_by(Resume.id.asc())
            ).all()
        )

    # 3. Run the existing matching algorithm.
    evaluation = evaluate_and_rank_candidates(
        job_description=job_description,
        resumes=resumes,
        required_skills=required_skills,
    )

    # 4. Save matching results with ownership information.
    if job_record is not None:

        db.execute(
            delete(MatchResult).where(
                MatchResult.job_id == job_record.id,
                MatchResult.user_id == user_id,
            )
        )

        for item in evaluation.rankings:
            db.add(
                MatchResult(
                    user_id=user_id,
                    job_id=job_record.id,
                    resume_id=item.resume_id,
                    overall_score=item.match_percentage,
                    skill_match_score=item.skill_match_score,
                    text_similarity_score=item.text_similarity_score,
                    matched_skills_json=item.matched_skills,
                    missing_skills_json=item.missing_skills,
                    extra_skills_json=item.extra_skills,
                    rank=item.rank,
                    explanation=item.explanation,
                )
            )

        db.commit()
        db.refresh(job_record)

        job_schema = job_to_response(job_record)

    else:
        job_schema = JobResponse(
            id=0,
            title=job_title,
            description=job_description,
            required_skills=evaluation.required_skills,
            created_at=datetime.now(timezone.utc),
        )

    message = (
        f"Evaluated and ranked {len(evaluation.rankings)} candidate(s)."
        if evaluation.rankings
        else "No uploaded resumes found to evaluate."
    )

    return MatchResponse(
        status="success",
        message=message,
        job=job_schema,
        total_candidates=len(evaluation.rankings),
        scoring_weights=evaluation.scoring_weights,
        rankings=[
            _ranked_to_schema(item)
            for item in evaluation.rankings
        ],
    )


@router.get("/jobs/{job_id}", response_model=MatchResponse)
def get_job_rankings(
    job_id: int,
    db: Session = Depends(get_db),
    user_id: str = Depends(get_current_user),
) -> MatchResponse:
    """Retrieve only the authenticated user's stored candidate rankings."""

    # 1. Verify job ownership.
    job_record = db.scalar(
        select(Job).where(
            Job.id == job_id,
            Job.user_id == user_id,
        )
    )

    if not job_record:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Job with id {job_id} was not found.",
        )

    # 2. Retrieve results belonging to this user and their resumes.
    stored_results = list(
        db.scalars(
            select(MatchResult)
            .join(Resume, MatchResult.resume_id == Resume.id)
            .where(
                MatchResult.job_id == job_id,
                MatchResult.user_id == user_id,
                Resume.user_id == user_id,
            )
            .order_by(MatchResult.rank.asc())
        ).all()
    )

    # 3. Convert results into API response objects.
    rankings: list[CandidateMatchResult] = []

    for result in stored_results:
        resume = result.resume

        rankings.append(
            CandidateMatchResult(
                rank=result.rank,
                resume_id=result.resume_id,
                candidate_name=resume.candidate_name,
                original_filename=resume.original_filename,
                email=resume.email,
                estimated_experience_years=(
                    resume.estimated_experience_years
                ),
                match_percentage=result.overall_score,
                skill_match_score=result.skill_match_score,
                text_similarity_score=result.text_similarity_score,
                matched_skills=result.matched_skills_json or [],
                missing_skills=result.missing_skills_json or [],
                extra_skills=result.extra_skills_json or [],
                candidate_skills=resume.skills_json or [],
                explanation=result.explanation,
            )
        )

    has_required_skills = bool(job_record.required_skills_json)

    weights = (
        {
            "skill_match": DEFAULT_SKILL_WEIGHT,
            "text_similarity": DEFAULT_TEXT_WEIGHT,
        }
        if has_required_skills
        else {
            "skill_match": 0.0,
            "text_similarity": 1.0,
        }
    )

    return MatchResponse(
        status="success",
        message=f"Loaded {len(rankings)} stored ranking(s) for '{job_record.title}'.",
        job=job_to_response(job_record),
        total_candidates=len(rankings),
        scoring_weights=weights,
        rankings=rankings,
    )