"""Rule-based and NLP-assisted resume parser for candidate profile extraction."""

from dataclasses import dataclass, field
import re

from app.services.skill_extractor import extract_skills

_EMAIL_REGEX = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_PHONE_REGEX = re.compile(
    r"(?<!\d)(?:\+?\d{1,3}[\s.-]?)?(?:\(?\d{3}\)?[\s.-]?)?\d{3}[\s.-]?\d{4}(?!\d)"
)
_URL_REGEX = re.compile(r"https?://|www\.|linkedin\.com|github\.com", re.IGNORECASE)

_SECTION_ALIASES: dict[str, tuple[str, ...]] = {
    "summary": ("summary", "professional summary", "profile", "objective", "about me"),
    "experience": (
        "experience",
        "work experience",
        "professional experience",
        "employment",
        "employment history",
        "work history",
        "career history",
        "internships",
    ),
    "education": (
        "education",
        "academic background",
        "academic qualifications",
        "qualifications",
        "academics",
    ),
    "skills": (
        "skills",
        "technical skills",
        "core competencies",
        "technologies",
        "tech stack",
        "tools & technologies",
    ),
    "projects": ("projects", "key projects", "personal projects", "academic projects"),
    "certifications": ("certifications", "licenses & certifications", "certificates", "awards"),
}

_NON_NAME_WORDS = {
    "resume",
    "curriculum",
    "vitae",
    "cv",
    "profile",
    "summary",
    "contact",
    "details",
    "portfolio",
    "engineer",
    "developer",
    "scientist",
    "analyst",
    "manager",
    "architect",
}

_DEGREE_KEYWORDS = (
    "bachelor",
    "master",
    "b.tech",
    "m.tech",
    "b.e.",
    "m.e.",
    "b.sc",
    "m.sc",
    "b.s.",
    "m.s.",
    "bca",
    "mca",
    "mba",
    "ph.d",
    "phd",
    "associate degree",
    "university",
    "institute of technology",
    "college",
)

_EXPLICIT_YEARS_REGEX = re.compile(
    r"\b(\d+(?:\.\d+)?)\+?\s*(?:years?|yrs?)\s+(?:of\s+)?(?:experience|exp)\b",
    re.IGNORECASE,
)
_YEAR_RANGE_REGEX = re.compile(
    r"\b(19\d{2}|20\d{2})\s*(?:-|–|—|to)\s*(19\d{2}|20\d{2}|present|current|now)\b",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class ParsedResume:
    """Structured candidate attributes extracted from resume text."""

    candidate_name: str | None = None
    email: str | None = None
    phone: str | None = None
    education: list[str] = field(default_factory=list)
    experience: list[str] = field(default_factory=list)
    estimated_experience_years: float | None = None
    skills: list[str] = field(default_factory=list)
    skills_by_category: dict[str, list[str]] = field(default_factory=dict)
    recommended_skills: list[str] = field(default_factory=list)


def extract_email(text: str) -> str | None:
    """Return the first email address found in the resume text."""
    match = _EMAIL_REGEX.search(text)
    return match.group(0) if match else None


def extract_phone(text: str) -> str | None:
    """Return the first plausible phone number (10-15 digits) found in text."""
    for match in _PHONE_REGEX.finditer(text):
        candidate = match.group(0).strip()
        digits = re.sub(r"\D", "", candidate)
        if 10 <= len(digits) <= 15:
            return candidate
    return None


def _normalize_header(line: str) -> str:
    """Normalize a candidate header line by stripping decorative punctuation."""
    cleaned = re.sub(r"^[\W_]+|[\W_]+$", "", line).strip().lower()
    cleaned = re.sub(r"\s+", " ", cleaned)
    return cleaned


def _detect_section_name(line: str) -> str | None:
    """Map a line to a canonical resume section key if it is a section heading."""
    if len(line) > 55:
        return None
    normalized = _normalize_header(line)
    if not normalized:
        return None
    for section_key, aliases in _SECTION_ALIASES.items():
        if normalized in aliases:
            return section_key
    return None


def extract_candidate_name(lines: list[str]) -> str | None:
    """Infer the candidate's full name from top resume lines."""
    for raw_line in lines[:10]:
        line = raw_line.strip()
        if not line:
            continue
        if _detect_section_name(line):
            continue

        # Handle headers formatted like "Jane Doe | Senior Backend Engineer" or "Name | email | phone"
        primary_segment = re.split(r"\s*[|•—–]\s*|\s+-\s+", line, maxsplit=1)[0].strip()
        if (
            not primary_segment
            or _EMAIL_REGEX.search(primary_segment)
            or _URL_REGEX.search(primary_segment)
            or extract_phone(primary_segment)
        ):
            continue

        cleaned = re.sub(r"[^A-Za-z.'\-\s]", " ", primary_segment)
        tokens = [token for token in cleaned.split() if token]

        if not (2 <= len(tokens) <= 4):
            continue
        if any(token.lower().strip(".") in _NON_NAME_WORDS for token in tokens):
            continue
        if all(len(token) >= 1 and token[0].isalpha() for token in tokens):
            return " ".join(token.title() if token.isupper() else token for token in tokens)

    return None


def split_sections(lines: list[str]) -> dict[str, list[str]]:
    """Group resume lines under detected section headings."""
    sections: dict[str, list[str]] = {}
    current_section: str | None = None

    for line in lines:
        stripped = line.strip()
        if not stripped:
            continue
        section_name = _detect_section_name(stripped)
        if section_name:
            current_section = section_name
            sections.setdefault(current_section, [])
            continue
        if current_section:
            sections[current_section].append(stripped)

    return sections


def _deduplicate_preserve_order(items: list[str], limit: int = 15) -> list[str]:
    """Remove duplicate lines while preserving original order and capping length."""
    seen: set[str] = set()
    result: list[str] = []
    for item in items:
        cleaned = re.sub(r"^[\-\*•\u2022]+\s*", "", item).strip()
        if not cleaned or len(cleaned) < 4:
            continue
        key = cleaned.lower()
        if key not in seen:
            seen.add(key)
            result.append(cleaned)
            if len(result) >= limit:
                break
    return result


def extract_education(lines: list[str], sections: dict[str, list[str]]) -> list[str]:
    """Extract education entries from the education section or degree keywords."""
    section_lines = sections.get("education", [])
    if section_lines:
        return _deduplicate_preserve_order(section_lines, limit=10)

    fallback_lines = [
        line
        for line in lines
        if any(keyword in line.lower() for keyword in _DEGREE_KEYWORDS)
    ]
    return _deduplicate_preserve_order(fallback_lines, limit=6)


def extract_experience(sections: dict[str, list[str]]) -> list[str]:
    """Extract work experience lines from detected experience sections."""
    section_lines = sections.get("experience", [])
    if not section_lines:
        return []
    return _deduplicate_preserve_order(section_lines, limit=15)


def estimate_experience_years(
    raw_text: str,
    experience_lines: list[str],
    current_year: int = 2026,
) -> float | None:
    """Estimate total years of experience from explicit mentions or date ranges."""
    explicit_matches = [
        float(match.group(1)) for match in _EXPLICIT_YEARS_REGEX.finditer(raw_text)
    ]
    if explicit_matches:
        return round(max(explicit_matches), 1)

    target_text = "\n".join(experience_lines) if experience_lines else ""
    if not target_text:
        return None

    intervals: list[tuple[int, int]] = []
    for match in _YEAR_RANGE_REGEX.finditer(target_text):
        start_year = int(match.group(1))
        end_token = match.group(2).lower()
        end_year = current_year if end_token in {"present", "current", "now"} else int(end_token)
        if 1970 <= start_year <= end_year <= current_year + 1:
            intervals.append((start_year, end_year))

    if not intervals:
        return None

    # Merge overlapping date intervals to avoid double-counting concurrent roles.
    intervals.sort()
    merged: list[list[int]] = [[intervals[0][0], intervals[0][1]]]
    for start, end in intervals[1:]:
        if start <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], end)
        else:
            merged.append([start, end])

    total_years = sum(max(1, end - start) for start, end in merged)
    return float(total_years)


def parse_resume_text(raw_text: str) -> ParsedResume:
    """Parse extracted resume text into structured candidate profile fields and skills."""
    if not raw_text or not raw_text.strip():
        return ParsedResume()

    lines = [line.strip() for line in raw_text.split("\n") if line.strip()]
    sections = split_sections(lines)

    education = extract_education(lines, sections)
    experience = extract_experience(sections)
    skill_result = extract_skills(raw_text)

    return ParsedResume(
        candidate_name=extract_candidate_name(lines),
        email=extract_email(raw_text),
        phone=extract_phone(raw_text),
        education=education,
        experience=experience,
        estimated_experience_years=estimate_experience_years(raw_text, experience),
        skills=skill_result.skills,
        skills_by_category=skill_result.skills_by_category,
        recommended_skills=skill_result.recommended_skills,
    )
