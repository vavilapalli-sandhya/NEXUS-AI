"""Job description creation, listing, and management API endpoints."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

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


@router.post("", response_model=JobResponse, status_code=status.HTTP_201_CREATED)
def create_job(payload: JobCreate, db: Session = Depends(get_db)) -> JobResponse:
    """Create a job posting and automatically extract required technical skills."""
    required_skills = extract_job_required_skills(
        payload.description,
        explicit_skills=payload.required_skills,
    )
    job = Job(
        title=payload.title,
        description=payload.description,
        required_skills_json=required_skills,
    )
    db.add(job)
    db.commit()
    db.refresh(job)
    return job_to_response(job)


@router.get("", response_model=JobListResponse)
def list_jobs(db: Session = Depends(get_db)) -> JobListResponse:
    """List all saved job descriptions ordered from newest to oldest."""
    records = db.scalars(select(Job).order_by(Job.created_at.desc(), Job.id.desc())).all()
    return JobListResponse(
        total=len(records),
        jobs=[job_to_response(item) for item in records],
    )


@router.get("/{job_id}", response_model=JobResponse)
def get_job(job_id: int, db: Session = Depends(get_db)) -> JobResponse:
    """Retrieve a single job description and its extracted requirements."""
    job = db.get(Job, job_id)
    if not job:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Job with id {job_id} was not found.",
        )
    return job_to_response(job)


@router.delete("/{job_id}", response_model=JobDeleteResponse)
def delete_job(job_id: int, db: Session = Depends(get_db)) -> JobDeleteResponse:
    """Delete a saved job description and its associated match results."""
    job = db.get(Job, job_id)
    if not job:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Job with id {job_id} was not found.",
        )
    title = job.title
    db.delete(job)
    db.commit()
    return JobDeleteResponse(
        status="success",
        message=f"Deleted job '{title}'.",
        deleted_id=job_id,
    )
