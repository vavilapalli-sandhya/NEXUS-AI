"""SQLAlchemy ORM model for uploaded candidate resumes and parsed profile data."""

from datetime import datetime, timezone
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, Float, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base

if TYPE_CHECKING:
    from app.models.match_result import MatchResult


class Resume(Base):
    """Represents an uploaded resume file, extracted text, and parsed candidate info."""

    __tablename__ = "resumes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[str | None] = mapped_column(
    String(36),
    nullable=True,
    index=True,
)
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    stored_filename: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    file_path: Mapped[str] = mapped_column(String(500), nullable=False)
    file_extension: Mapped[str] = mapped_column(String(16), nullable=False)
    content_type: Mapped[str | None] = mapped_column(String(128), nullable=True)
    file_size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    upload_status: Mapped[str] = mapped_column(String(32), default="uploaded", nullable=False)

    # Step 3: Text extraction, resume parsing, and skill detection fields
    parse_status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False)
    raw_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    candidate_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    phone: Mapped[str | None] = mapped_column(String(64), nullable=True)
    education_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    experience_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    estimated_experience_years: Mapped[float | None] = mapped_column(Float, nullable=True)
    skills_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    skills_by_category_json: Mapped[dict[str, list[str]]] = mapped_column(
        JSON, default=dict, nullable=False
    )
    recommended_skills_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    parse_warnings_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    parsed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    match_results: Mapped[list["MatchResult"]] = relationship(
        back_populates="resume",
        cascade="all, delete-orphan",
    )
