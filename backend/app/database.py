"""SQLAlchemy database engine, session management, and initialization helpers."""

from collections.abc import Generator

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import settings

connect_args = (
    {"check_same_thread": False}
    if settings.DATABASE_URL.startswith("sqlite")
    else {}
)

engine = create_engine(
    settings.DATABASE_URL,
    connect_args=connect_args,
    echo=False,
    pool_pre_ping=True,
    pool_recycle=300,
)

SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine,
)


class Base(DeclarativeBase):
    """Base class for all SQLAlchemy ORM models."""


def get_db() -> Generator[Session, None, None]:
    """Yield a scoped database session per request and close it safely."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def _migrate_sqlite_resume_columns() -> None:
    """Add Step 3 columns if an existing SQLite resumes table predates them."""
    if not settings.DATABASE_URL.startswith("sqlite"):
        return

    inspector = inspect(engine)
    if "resumes" not in inspector.get_table_names():
        return

    existing = {col["name"] for col in inspector.get_columns("resumes")}
    missing_ddls: dict[str, str] = {
        "parse_status": "VARCHAR(32) NOT NULL DEFAULT 'pending'",
        "raw_text": "TEXT",
        "candidate_name": "VARCHAR(255)",
        "email": "VARCHAR(255)",
        "phone": "VARCHAR(64)",
        "education_json": "JSON NOT NULL DEFAULT '[]'",
        "experience_json": "JSON NOT NULL DEFAULT '[]'",
        "estimated_experience_years": "FLOAT",
        "skills_json": "JSON NOT NULL DEFAULT '[]'",
        "skills_by_category_json": "JSON NOT NULL DEFAULT '{}'",
        "recommended_skills_json": "JSON NOT NULL DEFAULT '[]'",
        "parse_warnings_json": "JSON NOT NULL DEFAULT '[]'",
        "parsed_at": "DATETIME",
    }

    with engine.begin() as conn:
        for column_name, ddl in missing_ddls.items():
            if column_name not in existing:
                conn.execute(text(f"ALTER TABLE resumes ADD COLUMN {column_name} {ddl}"))


def init_db() -> None:
    """Create database tables for all registered ORM models."""
    import app.models  # noqa: F401

    Base.metadata.create_all(bind=engine)
    _migrate_sqlite_resume_columns()
