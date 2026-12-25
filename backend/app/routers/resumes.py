"""Resume upload, parsing, skill detection, and management API endpoints."""

from datetime import datetime, timezone
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.config import settings
from app.database import get_db
from app.models.resume import Resume
from app.schemas.resume import (
    ResumeDeleteResponse,
    ResumeDetailResponse,
    ResumeListResponse,
    ResumeUploadResponse,
    resume_to_detail,
    resume_to_summary,
)
from app.services.file_storage import (
    ValidatedUpload,
    delete_stored_file,
    save_validated_upload,
    validate_upload_file,
)
from app.services.resume_parser import parse_resume_text
from app.services.text_extractor import extract_text_from_file

router = APIRouter(prefix="/resumes", tags=["Resumes"])


def _apply_extraction_and_parsing(record: Resume, file_path: Path) -> None:
    """Extract text from disk, parse candidate profile & skills, and populate ORM fields."""
    extraction = extract_text_from_file(file_path, record.file_extension)
    parsed = parse_resume_text(extraction.raw_text)

    warnings = list(extraction.warnings)
    if extraction.raw_text and not parsed.skills:
        warnings.append("No recognized skills from the taxonomy were detected.")

    record.raw_text = extraction.raw_text or None
    record.candidate_name = parsed.candidate_name
    record.email = parsed.email
    record.phone = parsed.phone
    record.education_json = parsed.education
    record.experience_json = parsed.experience
    record.estimated_experience_years = parsed.estimated_experience_years
    record.skills_json = parsed.skills
    record.skills_by_category_json = parsed.skills_by_category
    record.recommended_skills_json = parsed.recommended_skills
    record.parse_warnings_json = warnings
    record.parse_status = "warning" if not extraction.raw_text else "parsed"
    record.parsed_at = datetime.now(timezone.utc)


def _get_owned_resume(
    resume_id: int,
    user_id: str,
    db: Session,
) -> Resume:
    """Retrieve a resume only if it belongs to the authenticated user."""

    record = db.scalar(
        select(Resume).where(
            Resume.id == resume_id,
            Resume.user_id == user_id,
        )
    )

    if not record:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Resume with id {resume_id} was not found.",
        )

    return record


@router.post(
    "/upload",
    response_model=ResumeUploadResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_resumes(
    files: list[UploadFile] = File(..., description="One or more PDF/DOCX resume files"),
    db: Session = Depends(get_db),
    user_id: str = Depends(get_current_user),
) -> ResumeUploadResponse:
    """Upload and parse resumes for the authenticated user."""

    if not files:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Please provide at least one resume file to upload.",
        )

    validated_uploads: list[ValidatedUpload] = []

    for upload_file in files:
        try:
            validated = await validate_upload_file(
                upload_file=upload_file,
                max_file_size_bytes=settings.max_file_size_bytes,
            )
            validated_uploads.append(validated)
        finally:
            await upload_file.close()

    saved_paths: list[Path] = []
    created_records: list[Resume] = []

    try:
        for validated in validated_uploads:
            saved_path = save_validated_upload(validated, settings.UPLOAD_DIR)
            saved_paths.append(saved_path)

            record = Resume(
                user_id=user_id,
                original_filename=validated.original_filename,
                stored_filename=validated.stored_filename,
                file_path=str(saved_path),
                file_extension=validated.file_extension,
                content_type=validated.content_type,
                file_size_bytes=len(validated.content),
                upload_status="uploaded",
            )

            _apply_extraction_and_parsing(record, saved_path)

            db.add(record)
            created_records.append(record)

        db.commit()

        for record in created_records:
            db.refresh(record)

    except Exception:
        db.rollback()

        for path in saved_paths:
            delete_stored_file(path)

        raise

    return ResumeUploadResponse(
        status="success",
        message=f"Successfully uploaded and parsed {len(created_records)} resume(s).",
        uploaded_count=len(created_records),
        resumes=[resume_to_summary(item) for item in created_records],
    )


@router.get("", response_model=ResumeListResponse)
def list_resumes(
    db: Session = Depends(get_db),
    user_id: str = Depends(get_current_user),
) -> ResumeListResponse:
    """List only resumes belonging to the authenticated user."""

    records = db.scalars(
        select(Resume)
        .where(Resume.user_id == user_id)
        .order_by(Resume.created_at.desc(), Resume.id.desc())
    ).all()

    return ResumeListResponse(
        total=len(records),
        resumes=[resume_to_summary(item) for item in records],
    )


@router.get("/{resume_id}", response_model=ResumeDetailResponse)
def get_resume(
    resume_id: int,
    db: Session = Depends(get_db),
    user_id: str = Depends(get_current_user),
) -> ResumeDetailResponse:
    """Retrieve a resume only if it belongs to the authenticated user."""

    record = _get_owned_resume(resume_id, user_id, db)

    return resume_to_detail(record)


@router.post("/{resume_id}/reparse", response_model=ResumeDetailResponse)
def reparse_resume(
    resume_id: int,
    db: Session = Depends(get_db),
    user_id: str = Depends(get_current_user),
) -> ResumeDetailResponse:
    """Reparse only a resume belonging to the authenticated user."""

    record = _get_owned_resume(resume_id, user_id, db)

    file_path = Path(record.file_path)

    if not file_path.is_file():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Stored file for resume {resume_id} is missing from disk.",
        )

    _apply_extraction_and_parsing(record, file_path)

    db.commit()
    db.refresh(record)

    return resume_to_detail(record)


@router.delete("/{resume_id}", response_model=ResumeDeleteResponse)
def delete_resume(
    resume_id: int,
    db: Session = Depends(get_db),
    user_id: str = Depends(get_current_user),
) -> ResumeDeleteResponse:
    """Delete only a resume belonging to the authenticated user."""

    record = _get_owned_resume(resume_id, user_id, db)

    stored_path = record.file_path
    original_filename = record.original_filename

    db.delete(record)
    db.commit()

    delete_stored_file(stored_path)

    return ResumeDeleteResponse(
        status="success",
        message=f"Deleted resume '{original_filename}'.",
        deleted_id=resume_id,
    )