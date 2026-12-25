"""Job description creation, listing, and management API endpoints."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.database import get_db
from app.models.job import Job
from app.schemas.job import (
    JobCreate,
    JobDeleteResponse,
    JobListResponse,
    JobResponse,
    job_to_response,
)
from app.services.matcher import extract_job_required_skills

router = APIRouter(prefix="/jobs", tags=["Jobs"])


def _get_owned_job(
    job_id: int,
    user_id: str,
    db: Session,
) -> Job:
    """Retrieve a job only if it belongs to the authenticated user."""

    job = db.scalar(
        select(Job).where(
            Job.id == job_id,
            Job.user_id == user_id,
        )
    )

    if not job:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Job with id {job_id} was not found.",
        )

    return job


@router.post("", response_model=JobResponse, status_code=status.HTTP_201_CREATED)
def create_job(
    payload: JobCreate,
    db: Session = Depends(get_db),
    user_id: str = Depends(get_current_user),
) -> JobResponse:
    """Create a job posting for the authenticated user."""

    required_skills = extract_job_required_skills(
        payload.description,
        explicit_skills=payload.required_skills,
    )

    job = Job(
        user_id=user_id,
        title=payload.title,
        description=payload.description,
        required_skills_json=required_skills,
    )

    db.add(job)
    db.commit()
    db.refresh(job)

    return job_to_response(job)


@router.get("", response_model=JobListResponse)
def list_jobs(
    db: Session = Depends(get_db),
    user_id: str = Depends(get_current_user),
) -> JobListResponse:
    """List only jobs belonging to the authenticated user."""

    records = db.scalars(
        select(Job)
        .where(Job.user_id == user_id)
        .order_by(Job.created_at.desc(), Job.id.desc())
    ).all()

    return JobListResponse(
        total=len(records),
        jobs=[job_to_response(item) for item in records],
    )


@router.get("/{job_id}", response_model=JobResponse)
def get_job(
    job_id: int,
    db: Session = Depends(get_db),
    user_id: str = Depends(get_current_user),
) -> JobResponse:
    """Retrieve a job only if it belongs to the authenticated user."""

    job = _get_owned_job(job_id, user_id, db)

    return job_to_response(job)


@router.delete("/{job_id}", response_model=JobDeleteResponse)
def delete_job(
    job_id: int,
    db: Session = Depends(get_db),
    user_id: str = Depends(get_current_user),
) -> JobDeleteResponse:
    """Delete only a job belonging to the authenticated user."""

    job = _get_owned_job(job_id, user_id, db)

    title = job.title

    db.delete(job)
    db.commit()

    return JobDeleteResponse(
        status="success",
        message=f"Deleted job '{title}'.",
        deleted_id=job_id,
    )