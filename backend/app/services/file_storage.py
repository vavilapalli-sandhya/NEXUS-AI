"""File validation, sanitization, and safe storage utilities for uploaded resumes."""

from dataclasses import dataclass
from pathlib import Path
import re
import uuid

from fastapi import HTTPException, UploadFile, status

ALLOWED_EXTENSIONS = {".pdf", ".docx"}

ALLOWED_CONTENT_TYPES: dict[str, set[str]] = {
    ".pdf": {
        "application/pdf",
        "application/x-pdf",
        "application/octet-stream",
        "",
    },
    ".docx": {
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "application/octet-stream",
        "",
    },
}

_SAFE_STEM_PATTERN = re.compile(r"[^A-Za-z0-9._-]+")
_CHUNK_SIZE_BYTES = 1024 * 1024  # 1 MB


@dataclass(frozen=True)
class ValidatedUpload:
    """In-memory validated upload ready to be written safely to disk."""

    original_filename: str
    stored_filename: str
    file_extension: str
    content_type: str | None
    content: bytes


def sanitize_filename(filename: str) -> tuple[str, str]:
    """Return a safe filename stem and lowercase extension from an untrusted filename."""
    # Normalize both Windows and POSIX separators before extracting basename.
    normalized = filename.replace("\\", "/")
    basename = Path(normalized).name.strip()
    if not basename:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is missing a filename.",
        )

    extension = Path(basename).suffix.lower()
    raw_stem = Path(basename).stem

    safe_stem = _SAFE_STEM_PATTERN.sub("_", raw_stem)
    safe_stem = re.sub(r"_+", "_", safe_stem).strip("._-")
    if not safe_stem:
        safe_stem = "resume"

    return safe_stem[:80], extension


def generate_unique_filename(safe_stem: str, extension: str) -> str:
    """Generate a collision-free filename preserving a sanitized stem."""
    unique_suffix = uuid.uuid4().hex[:12]
    return f"{safe_stem}_{unique_suffix}{extension}"


def has_valid_file_signature(extension: str, content: bytes) -> bool:
    """Verify file magic bytes match the claimed PDF or DOCX format."""
    if extension == ".pdf":
        return content.lstrip().startswith(b"%PDF-")
    if extension == ".docx":
        return content.startswith(b"PK\x03\x04") or content.startswith(b"PK\x05\x06")
    return False


async def validate_upload_file(
    upload_file: UploadFile,
    max_file_size_bytes: int,
) -> ValidatedUpload:
    """Validate file type, size, filename safety, and binary signature."""
    raw_filename = upload_file.filename or ""
    safe_stem, extension = sanitize_filename(raw_filename)

    if extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Unsupported file format for '{Path(raw_filename).name}'. "
                "Only PDF (.pdf) and Word (.docx) resumes are allowed."
            ),
        )

    content_type = (upload_file.content_type or "").split(";")[0].strip().lower()
    if content_type not in ALLOWED_CONTENT_TYPES[extension]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Invalid MIME type '{content_type}' for '{Path(raw_filename).name}'."
            ),
        )

    # Read in chunks so oversized payloads fail without unbounded memory usage.
    chunks: list[bytes] = []
    total_bytes = 0
    while True:
        chunk = await upload_file.read(_CHUNK_SIZE_BYTES)
        if not chunk:
            break
        total_bytes += len(chunk)
        if total_bytes > max_file_size_bytes:
            max_mb = max_file_size_bytes / (1024 * 1024)
            raise HTTPException(
                status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                detail=(
                    f"File '{Path(raw_filename).name}' exceeds the maximum allowed "
                    f"size of {max_mb:g} MB."
                ),
            )
        chunks.append(chunk)

    content = b"".join(chunks)
    if total_bytes == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"File '{Path(raw_filename).name}' is empty.",
        )

    if not has_valid_file_signature(extension, content):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"File '{Path(raw_filename).name}' does not match a valid "
                f"{extension.upper()} file structure."
            ),
        )

    original_basename = Path(raw_filename.replace("\\", "/")).name.strip() or f"{safe_stem}{extension}"
    stored_filename = generate_unique_filename(safe_stem, extension)

    return ValidatedUpload(
        original_filename=original_basename,
        stored_filename=stored_filename,
        file_extension=extension,
        content_type=upload_file.content_type,
        content=content,
    )


def save_validated_upload(validated: ValidatedUpload, upload_dir: Path) -> Path:
    """Write a validated upload safely inside the configured upload directory."""
    resolved_dir = upload_dir.resolve()
    resolved_dir.mkdir(parents=True, exist_ok=True)

    destination = (resolved_dir / validated.stored_filename).resolve()
    if destination.parent != resolved_dir:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid storage destination path.",
        )

    destination.write_bytes(validated.content)
    return destination


def delete_stored_file(file_path: str | Path) -> None:
    """Remove a stored resume file from disk if it exists."""
    path = Path(file_path)
    if path.exists() and path.is_file():
        path.unlink()
