"""
Suggest job-title keywords for profile targets from a parsed CV profile.

Uses a local LLM with a post-filter title rule and a skills-based fallback.
"""

from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Literal

from pydantic import BaseModel, Field

from ..llm.base import Message, MessageType
from ..llm.router import TaskType
from ..llm.structured import parse_structured
from ..models.user_profile import Education, Project, UserProfile

if TYPE_CHECKING:
    from ..llm.router import LLMRouter

logger = logging.getLogger(__name__)

MIN_PASSING_TITLES = 3
MAX_TITLES = 8

ROLE_NOUNS: frozenset[str] = frozenset(
    {
        "engineer",
        "developer",
        "analyst",
        "scientist",
        "researcher",
        "architect",
        "specialist",
        "consultant",
        "associate",
        "administrator",
        "designer",
        "programmer",
        "intern",
    }
)

SENIORITY_TOKENS: frozenset[str] = frozenset(
    {
        "senior",
        "lead",
        "principal",
        "staff",
        "head",
        "director",
        "manager",
        "vp",
        "chief",
        "executive",
        "sr",
    }
)

SKILL_TITLE_RULES: tuple[tuple[tuple[str, ...], tuple[str, ...]], ...] = (
    (
        ("python", "fastapi", "django", "flask", "node", "nodejs"),
        ("Backend Engineer", "Software Engineer"),
    ),
    (
        ("sql", "postgresql", "mysql", "pandas", "numpy", "spark"),
        ("Data Analyst", "Data Engineer"),
    ),
    (
        ("pytorch", "tensorflow", "llm", "rag", "langchain", "machine learning"),
        ("AI Engineer", "Machine Learning Engineer"),
    ),
    (
        ("typescript", "react", "nextjs", "javascript"),
        ("Software Engineer", "Frontend Engineer"),
    ),
)

COMPUTING_DEGREE_HINTS: frozenset[str] = frozenset(
    {
        "computer",
        "computing",
        "software",
        "information technology",
        "data science",
        "artificial intelligence",
        "informatics",
    }
)


class TargetTitleAnswer(BaseModel):
    """LLM JSON answer for target job titles."""

    titles: list[str] = Field(default_factory=list)


@dataclass(frozen=True)
class TargetSuggestion:
    """
    Outcome of target title suggestion.

    Attributes:
        titles: Job titles for profile target keywords.
        source: ``llm`` when the model output passed the rule, else ``fallback``.
    """

    titles: list[str]
    source: Literal["llm", "fallback"]


def _normalize_title(title: str) -> str:
    """Collapse whitespace in one title."""
    return " ".join((title or "").split())


def _title_passes_rule(title: str) -> bool:
    """
    Return True when the title ends with a role noun and has no seniority word.

    Args:
        title: One proposed job title.

    Returns:
        True when the title is kept.
    """
    cleaned = _normalize_title(title)
    if not cleaned:
        return False
    words = cleaned.split()
    last = words[-1].rstrip(".,;").lower()
    if last not in ROLE_NOUNS:
        return False
    for word in words:
        token = word.lower().rstrip(".,;")
        if token in SENIORITY_TOKENS:
            return False
    return True


def filter_job_titles(raw: list[str]) -> list[str]:
    """
    Apply the title rule, dedupe case-insensitively, and cap count.

    Args:
        raw: Titles from the model or fallback builder.

    Returns:
        Filtered titles, at most ``MAX_TITLES``.
    """
    kept: list[str] = []
    seen: set[str] = set()
    for item in raw:
        title = _normalize_title(str(item))
        if not _title_passes_rule(title):
            continue
        key = title.casefold()
        if key in seen:
            continue
        seen.add(key)
        kept.append(title)
        if len(kept) >= MAX_TITLES:
            break
    return kept


def _skill_names(profile: UserProfile) -> list[str]:
    return [s.name.strip().lower() for s in profile.skills or [] if s.name.strip()]


def _skill_has_term(skill_name: str, term: str) -> bool:
    """
    Return whether a skill name contains a term as a whole word or phrase.

    Args:
        skill_name: One skill name in lower case.
        term: A lower-case skill term from ``SKILL_TITLE_RULES``.

    Returns:
        True for "rag" in "rag pipelines", False for "rag" in "storage".
    """
    pattern = rf"(?<![a-z0-9]){re.escape(term)}(?![a-z0-9])"
    return re.search(pattern, skill_name) is not None


def _has_computing_degree(education: list[Education]) -> bool:
    for row in education:
        degree = (row.degree or "").lower()
        if any(hint in degree for hint in COMPUTING_DEGREE_HINTS):
            return True
    return False


def fallback_titles_from_profile(profile: UserProfile) -> list[str]:
    """
    Build job titles from skills and education when the model output fails.

    Args:
        profile: Parsed user profile.

    Returns:
        Title list before ``filter_job_titles`` (may include invalid rows).
    """
    names = _skill_names(profile)
    titles: list[str] = []
    for needles, options in SKILL_TITLE_RULES:
        if any(_skill_has_term(name, needle) for name in names for needle in needles):
            titles.extend(options)
    if _has_computing_degree(list(profile.education or [])):
        titles.append("Software Engineer")
    if not titles:
        titles.append("Software Engineer")
    return titles


def _profile_context(profile: UserProfile) -> dict[str, Any]:
    """Build a small JSON-safe summary for the LLM (no raw CV file)."""
    skills = [s.name for s in profile.skills or [] if s.name.strip()][:40]
    projects: list[dict[str, Any]] = []
    for proj in profile.projects or []:
        if not isinstance(proj, Project):
            continue
        projects.append(
            {
                "name": proj.name,
                "technologies": list(proj.technologies or [])[:12],
            }
        )
        if len(projects) >= 8:
            break
    education: list[dict[str, str]] = []
    for edu in profile.education or []:
        if not isinstance(edu, Education):
            continue
        education.append(
            {
                "degree": edu.degree or "",
                "school": edu.school or "",
            }
        )
    summary = (profile.summary or "").strip()
    if len(summary) > 400:
        summary = summary[:400] + "…"
    return {
        "skills": skills,
        "projects": projects,
        "education": education,
        "summary": summary,
    }


def _llm_titles(profile: UserProfile, llm_router: LLMRouter) -> list[str] | None:
    """
    Call the LLM for title suggestions.

    Returns:
        Raw title strings, or None on failure.
    """
    context = _profile_context(profile)
    system = (
        "You suggest job titles that employers put in job postings. "
        'Return JSON only: {"titles": ["..."]}. '
        "Give 5 to 8 titles for an entry-level candidate. "
        "Good: Software Engineer, AI Engineer, Machine Learning Engineer, "
        "Data Engineer, Backend Engineer. "
        "Bad: Computer Science, AI Systems, Agent Memory Pipelines "
        "(topics or project names). "
        "Do not use Senior, Lead, Principal, or similar seniority words."
    )
    user = json.dumps(context, ensure_ascii=True)
    messages = [
        Message(role=MessageType.SYSTEM, content=system),
        Message(role=MessageType.USER, content=user),
    ]
    try:
        response = llm_router.generate(
            messages=messages,
            task_type=TaskType.RESUME_ANALYSIS,
            temperature=0.2,
            max_tokens=400,
            response_schema=TargetTitleAnswer.model_json_schema(),
        )
        answer = parse_structured(response.content, TargetTitleAnswer)
        return list(answer.titles)
    except Exception as exc:
        logger.warning("Target title LLM failed: %s", exc)
        return None


def suggest_target_titles(
    profile: UserProfile,
    llm_router: LLMRouter | None,
) -> TargetSuggestion:
    """
    Suggest profile target keywords as job titles.

    Args:
        profile: Parsed profile (skills, projects, education, summary only).
        llm_router: Router for the local or configured model.

    Returns:
        Titles and whether they came from the LLM or the skills fallback.
    """
    raw = _llm_titles(profile, llm_router) if llm_router is not None else None
    if raw is not None:
        filtered = filter_job_titles(raw)
        if len(filtered) >= MIN_PASSING_TITLES:
            return TargetSuggestion(titles=filtered, source="llm")

    fallback_raw = fallback_titles_from_profile(profile)
    filtered = filter_job_titles(fallback_raw)
    if not filtered:
        filtered = ["Software Engineer"]
    return TargetSuggestion(titles=filtered, source="fallback")
