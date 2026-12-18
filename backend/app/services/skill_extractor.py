"""Skill detection and taxonomy normalization engine."""

from dataclasses import dataclass, field
from functools import lru_cache
import json
from pathlib import Path
import re

_TAXONOMY_PATH = Path(__file__).resolve().parent / "data" / "skills_taxonomy.json"


@dataclass(frozen=True)
class CompiledSkillRule:
    """Compiled regex rules for a canonical skill within a category."""

    category: str
    name: str
    patterns: tuple[re.Pattern[str], ...]


@dataclass(frozen=True)
class SkillExtractionResult:
    """Detected skills grouped by category alongside relevant complementary skills."""

    skills: list[str] = field(default_factory=list)
    skills_by_category: dict[str, list[str]] = field(default_factory=dict)
    recommended_skills: list[str] = field(default_factory=list)


def _compile_alias_pattern(alias: str, case_sensitive: bool) -> re.Pattern[str]:
    """Compile a boundary-aware regex pattern that supports punctuation like C++ or .NET."""
    clean_alias = alias.strip()
    escaped = re.escape(clean_alias)
    flags = 0 if case_sensitive else re.IGNORECASE
    # Allow sentence-ending periods (e.g. "Docker.") while blocking domain/identifier suffixes (e.g. "docker.com").
    leading = r"(?<![A-Za-z0-9_+#.])" if clean_alias.startswith(".") else r"(?<![A-Za-z0-9_+#])(?<![A-Za-z]\.)"
    trailing = r"(?![A-Za-z0-9_+#]|\.[A-Za-z0-9_])"
    return re.compile(rf"{leading}{escaped}{trailing}", flags)


@lru_cache(maxsize=1)
def load_skill_rules() -> tuple[CompiledSkillRule, ...]:
    """Load and compile skill matching rules from the taxonomy JSON file."""
    with _TAXONOMY_PATH.open("r", encoding="utf-8") as handle:
        raw_taxonomy: dict[str, list[dict[str, object]]] = json.load(handle)

    rules: list[CompiledSkillRule] = []
    for category, entries in raw_taxonomy.items():
        for entry in entries:
            name = str(entry["name"])
            aliases = [str(alias) for alias in entry.get("aliases", [])]  # type: ignore[union-attr]
            global_case_sensitive = bool(entry.get("case_sensitive", False))
            cs_aliases = set(
                str(a) for a in entry.get("case_sensitive_aliases", [])  # type: ignore[union-attr]
            )
            patterns = tuple(
                _compile_alias_pattern(
                    alias,
                    case_sensitive=(global_case_sensitive or alias in cs_aliases),
                )
                for alias in aliases
            )
            rules.append(CompiledSkillRule(category=category, name=name, patterns=patterns))

    return tuple(rules)


def extract_skills(text: str, max_recommendations: int = 8) -> SkillExtractionResult:
    """Detect canonical skills from text and suggest missing domain-relevant skills."""
    if not text or not text.strip():
        return SkillExtractionResult()

    rules = load_skill_rules()
    detected_skills: list[str] = []
    skills_by_category: dict[str, list[str]] = {}
    detected_set: set[str] = set()
    category_catalog: dict[str, list[str]] = {}

    for rule in rules:
        category_catalog.setdefault(rule.category, []).append(rule.name)
        if any(pattern.search(text) for pattern in rule.patterns):
            if rule.name not in detected_set:
                detected_set.add(rule.name)
                detected_skills.append(rule.name)
                skills_by_category.setdefault(rule.category, []).append(rule.name)

    # Suggest missing skills from categories where the candidate already shows strength.
    recommended_skills: list[str] = []
    for category in skills_by_category:
        for candidate_skill in category_catalog.get(category, []):
            if candidate_skill not in detected_set and candidate_skill not in recommended_skills:
                recommended_skills.append(candidate_skill)
                if len(recommended_skills) >= max_recommendations:
                    break
        if len(recommended_skills) >= max_recommendations:
            break

    return SkillExtractionResult(
        skills=detected_skills,
        skills_by_category=skills_by_category,
        recommended_skills=recommended_skills,
    )
