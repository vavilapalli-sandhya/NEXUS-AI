"""Modular NLP/ML job matching and candidate ranking engine."""

from dataclasses import dataclass
from typing import Sequence

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from app.models.resume import Resume
from app.services.skill_extractor import extract_skills

DEFAULT_SKILL_WEIGHT = 0.70
DEFAULT_TEXT_WEIGHT = 0.30


@dataclass(frozen=True)
class RankedCandidate:
    """Computed matching metrics and rank for a single candidate resume."""

    rank: int
    resume_id: int
    candidate_name: str | None
    original_filename: str
    email: str | None
    estimated_experience_years: float | None
    match_percentage: float
    skill_match_score: float
    text_similarity_score: float
    matched_skills: list[str]
    missing_skills: list[str]
    extra_skills: list[str]
    candidate_skills: list[str]
    explanation: str


@dataclass(frozen=True)
class JobMatchEvaluation:
    """Full ranking output and effective weights for a job matching run."""

    required_skills: list[str]
    scoring_weights: dict[str, float]
    rankings: list[RankedCandidate]


def extract_job_required_skills(
    description: str,
    explicit_skills: Sequence[str] | None = None,
) -> list[str]:
    """Extract canonical skills from a job description and merge optional explicit skills."""
    detected = extract_skills(description, max_recommendations=0).skills
    merged: list[str] = []
    seen_lower: set[str] = set()

    for skill in detected:
        key = skill.lower()
        if key not in seen_lower:
            seen_lower.add(key)
            merged.append(skill)

    if explicit_skills:
        for raw_skill in explicit_skills:
            cleaned = raw_skill.strip()
            if not cleaned:
                continue
            # Normalize against taxonomy if recognized; otherwise preserve cleaned label.
            normalized_hits = extract_skills(cleaned, max_recommendations=0).skills
            candidates = normalized_hits if normalized_hits else [cleaned]
            for candidate in candidates:
                key = candidate.lower()
                if key not in seen_lower:
                    seen_lower.add(key)
                    merged.append(candidate)

    return merged


def compute_tfidf_similarities(
    job_description: str,
    candidate_texts: Sequence[str],
) -> list[float]:
    """Compute TF-IDF cosine similarity (0-100) between a job description and resumes."""
    if not job_description.strip() or not candidate_texts:
        return [0.0 for _ in candidate_texts]

    documents = [job_description, *(text or "" for text in candidate_texts)]
    vectorizer = TfidfVectorizer(
        stop_words="english",
        ngram_range=(1, 2),
        lowercase=True,
    )

    try:
        tfidf_matrix = vectorizer.fit_transform(documents)
    except ValueError:
        # Occurs when all documents contain only stopwords or empty tokens.
        return [0.0 for _ in candidate_texts]

    job_vector = tfidf_matrix[0:1]
    resume_vectors = tfidf_matrix[1:]
    raw_similarities = cosine_similarity(job_vector, resume_vectors).flatten()

    scores: list[float] = []
    for text, sim in zip(candidate_texts, raw_similarities):
        if not text or not text.strip():
            scores.append(0.0)
        else:
            clamped = max(0.0, min(1.0, float(sim)))
            scores.append(round(clamped * 100.0, 2))
    return scores


def _build_explanation(
    required_count: int,
    matched_count: int,
    skill_score: float,
    text_score: float,
    has_resume_text: bool,
    has_candidate_skills: bool,
) -> str:
    """Generate a concise, human-readable explanation of the candidate's score."""
    if not has_resume_text and not has_candidate_skills:
        return "No extractable text or skills were found in this resume."
    if required_count == 0:
        return (
            "No standardized skills were extracted from the job description; "
            f"ranked by full-text similarity ({text_score:.1f}%)."
        )
    if not has_candidate_skills:
        return (
            f"Matched 0 of {required_count} required skills (no detected resume skills); "
            f"text similarity is {text_score:.1f}%."
        )
    return (
        f"Matched {matched_count} of {required_count} required skills ({skill_score:.1f}%) "
        f"with {text_score:.1f}% job description text similarity."
    )


def evaluate_and_rank_candidates(
    job_description: str,
    resumes: Sequence[Resume],
    required_skills: Sequence[str] | None = None,
    skill_weight: float = DEFAULT_SKILL_WEIGHT,
    text_weight: float = DEFAULT_TEXT_WEIGHT,
) -> JobMatchEvaluation:
    """Score and rank candidate resumes against a job description."""
    effective_required = (
        list(required_skills)
        if required_skills is not None
        else extract_job_required_skills(job_description)
    )

    if not resumes:
        weights = (
            {"skill_match": skill_weight, "text_similarity": text_weight}
            if effective_required
            else {"skill_match": 0.0, "text_similarity": 1.0}
        )
        return JobMatchEvaluation(
            required_skills=effective_required,
            scoring_weights=weights,
            rankings=[],
        )

    if effective_required:
        active_skill_weight = skill_weight
        active_text_weight = text_weight
    else:
        active_skill_weight = 0.0
        active_text_weight = 1.0

    # Combine raw text with canonical detected skills so resumes with sparse prose still score fairly.
    candidate_texts = [
        "\n".join(filter(None, [resume.raw_text or "", " ".join(resume.skills_json or [])]))
        for resume in resumes
    ]
    text_scores = compute_tfidf_similarities(job_description, candidate_texts)

    required_lookup = {skill.lower(): skill for skill in effective_required}
    unsorted_items: list[dict[str, object]] = []

    for resume, text_score in zip(resumes, text_scores):
        candidate_skills = list(resume.skills_json or [])
        candidate_skill_map = {skill.lower(): skill for skill in candidate_skills}

        matched_skills = [
            skill for skill in effective_required if skill.lower() in candidate_skill_map
        ]
        missing_skills = [
            skill for skill in effective_required if skill.lower() not in candidate_skill_map
        ]
        extra_skills = [
            skill for skill in candidate_skills if skill.lower() not in required_lookup
        ]

        if effective_required:
            skill_score = round((len(matched_skills) / len(effective_required)) * 100.0, 2)
        else:
            skill_score = 0.0

        overall = round(
            (active_skill_weight * skill_score) + (active_text_weight * text_score),
            2,
        )
        explanation = _build_explanation(
            required_count=len(effective_required),
            matched_count=len(matched_skills),
            skill_score=skill_score,
            text_score=text_score,
            has_resume_text=bool((resume.raw_text or "").strip()),
            has_candidate_skills=bool(candidate_skills),
        )

        unsorted_items.append(
            {
                "resume": resume,
                "overall": overall,
                "skill_score": skill_score,
                "text_score": text_score,
                "matched_skills": matched_skills,
                "missing_skills": missing_skills,
                "extra_skills": extra_skills,
                "candidate_skills": candidate_skills,
                "explanation": explanation,
            }
        )

    unsorted_items.sort(
        key=lambda item: (
            -float(item["overall"]),  # type: ignore[arg-type]
            -float(item["skill_score"]),  # type: ignore[arg-type]
            -len(item["matched_skills"]),  # type: ignore[arg-type]
            -(item["resume"].estimated_experience_years or 0.0),  # type: ignore[union-attr]
            item["resume"].id,  # type: ignore[union-attr]
        )
    )

    ranked_candidates: list[RankedCandidate] = []
    for index, item in enumerate(unsorted_items, start=1):
        resume: Resume = item["resume"]  # type: ignore[assignment]
        ranked_candidates.append(
            RankedCandidate(
                rank=index,
                resume_id=resume.id,
                candidate_name=resume.candidate_name,
                original_filename=resume.original_filename,
                email=resume.email,
                estimated_experience_years=resume.estimated_experience_years,
                match_percentage=float(item["overall"]),  # type: ignore[arg-type]
                skill_match_score=float(item["skill_score"]),  # type: ignore[arg-type]
                text_similarity_score=float(item["text_score"]),  # type: ignore[arg-type]
                matched_skills=list(item["matched_skills"]),  # type: ignore[arg-type]
                missing_skills=list(item["missing_skills"]),  # type: ignore[arg-type]
                extra_skills=list(item["extra_skills"]),  # type: ignore[arg-type]
                candidate_skills=list(item["candidate_skills"]),  # type: ignore[arg-type]
                explanation=str(item["explanation"]),
            )
        )

    return JobMatchEvaluation(
        required_skills=effective_required,
        scoring_weights={
            "skill_match": active_skill_weight,
            "text_similarity": active_text_weight,
        },
        rankings=ranked_candidates,
    )
