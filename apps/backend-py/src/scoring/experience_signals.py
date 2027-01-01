"""
Job Raider - Experience signals of a job posting

Finds two signals in a job: the years of experience that it asks for, and
whether it says that fresh graduates are welcome (job-card-labels task). The
job card shows both as labels. In fresh graduate mode, a fresh-grad-friendly
posting is not capped for its required years.

The years come from the posting text only, as a range when the text states
one (change F): the MyCareersFuture form field is not used here, because
it can differ from what the employer wrote. The digest shows it under its own
name (``form_required_years``). The labelled set ``tests/fixtures/eval/experience_signals``
checks the text rules.

Author: Job Raider
Date: 2026-11-16
"""

from __future__ import annotations

import re
from typing import Any, List, Optional, Tuple

NUMBER_WORDS = {
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
    "eleven": 11,
    "twelve": 12,
    "fifteen": 15,
    "twenty": 20,
}
_NUMBER = r"(\d+(?:\.\d+)?|" + "|".join(NUMBER_WORDS) + r")(?:\s*\(\d+\))?"
# A number of years, then "experience" within a few words: "3+ years of
# experience", "3-5 years of relevant experience", "8 or more years of
# full stack web development experience", "2 yrs experience".
_YEARS = (
    rf"\b{_NUMBER}\s*(?:\+|plus)?\s*(?:(?:-|–|to)\s*{_NUMBER}\s*)?(?:\+\s*)?"
    r"(?:or\s+more\s+)?(?:years?|yrs?)\b"
)
YEARS_RE = re.compile(
    _YEARS + r"(?:\W+[\w-]+){0,6}?\W+experience",
    re.IGNORECASE,
)
# "Experience" first: "Experience: 3 years", "experience of at least 2 years".
EXPERIENCE_FIRST_RE = re.compile(
    r"\bexperience\b\W+(?:(?:of|required|needed|level|at\s+least|minimum|min)\W+){0,3}"
    + _YEARS,
    re.IGNORECASE,
)
# Years of work without the word "experience": "3+ years building web apps".
WORK_YEARS_RE = re.compile(
    _YEARS + r"['’]?\s+(?:in|as|building|developing|designing|working|writing|coding|"
    r"programming)\b(?!\s+(?:business|operation|existence|the\s+market|a\s+row))",
    re.IGNORECASE,
)
# Such a phrase counts only as a requirement ("3+", "2-4", "at least 3",
# "minimum 3"), and not in a sentence about the company or the contract.
REQUIREMENT_CUE_RE = re.compile(
    r"\b(?:at\s+least|minimum(?:\s+of)?|min\.?)\s*$", re.IGNORECASE
)
NOT_CANDIDATE_RE = re.compile(
    r"\b(?:our|us|we\s+have|founded|company|contract|old)\b", re.IGNORECASE
)
# Sentences that make the years optional.
OPTIONAL_RE = re.compile(
    r"\b(preferred|advantage|advantageous|a plus|bonus|nice to have|desirable)\b",
    re.IGNORECASE,
)
FRESH_SUBJECT_RE = re.compile(r"\b(?:fresh|recent)\s+grad(?:uate)?s?\b", re.IGNORECASE)
FRESH_CUE_RE = re.compile(
    r"\b(welcome[ds]?|encouraged|may apply|can apply|invited|considered|eligible|"
    r"open to|suitable)\b",
    re.IGNORECASE,
)
NEGATION_RE = re.compile(r"\b(not|never|need not|cannot)\b|n't\b", re.IGNORECASE)
NO_EXPERIENCE_RE = re.compile(
    r"\bno\s+(?:prior\s+|previous\s+|work\s+)?experience\s+(?:is\s+)?"
    r"(?:required|needed|necessary)\b",
    re.IGNORECASE,
)
# A title that names graduates ("AI Engineer Graduate - 2027 Start"). Study
# offices and university student posts are not graduate jobs.
GRADUATE_TITLE_RE = re.compile(
    r"\b(?:fresh|new|recent)\s+grad(?:uate)?s?\b"
    r"|(?<!post-)(?<!under-)\bgraduate\b"
    r"(?!\s+(?:school|studies|student|admission|education|diploma|research|assistant))",
    re.IGNORECASE,
)
NO_EXPERIENCE_TITLE_RE = re.compile(
    r"\bno\s+exp(?:erience)?\s+(?:required|needed|necessary)\b", re.IGNORECASE
)
# An upper limit just before a match ("up to 2 years", "less than 2 years"): the
# range is 0 to N. "No less than 2 years" is a minimum.
UP_TO_RE = re.compile(
    r"\b(?:up\s+to|(?<!no )(?<!not )(?:less|fewer)\s+than|(?:no|not)\s+more\s+than)\s*$",
    re.IGNORECASE,
)
# "Preferably" just before a match makes only those years optional. In "3+ years
# of experience, preferably in banking" the years stay a requirement.
PREFERABLY_RE = re.compile(
    r"\bpreferably\s+(?:with\s+)?(?:(?:at\s+least|(?:a\s+)?minimum(?:\s+of)?)\s+)?$",
    re.IGNORECASE,
)
YearsRange = Tuple[float, Optional[float]]
"""Minimum and maximum years (maximum None when the text states only a minimum)."""

# A sentence ends at ".", "!", "?", or ";" before a space or the end, or at a
# new line, so "2.5 years" stays in one sentence.
SENTENCE_END_RE = re.compile(r"[.!?;]+(?=\s|$)|\n+")


def _sentences(text: str) -> List[str]:
    """
    Split a text into sentences.

    Args:
        text: The text.

    Returns:
        The non-empty sentences.
    """
    return [part.strip() for part in SENTENCE_END_RE.split(text) if part.strip()]


def _number(token: str) -> float:
    """
    Read a number token: digits or a number word.

    Args:
        token: For example "3", "2.5", or "three".

    Returns:
        The number.
    """
    word = token.lower()
    return float(NUMBER_WORDS[word]) if word in NUMBER_WORDS else float(token)


def _years_matches(sentence: str) -> List[re.Match[str]]:
    """
    Find the phrases of a sentence that ask for years of experience.

    Args:
        sentence: One sentence of the posting text.

    Returns:
        The matches; group 1 is the minimum, group 2 the maximum or None.
    """
    matches = [
        *YEARS_RE.finditer(sentence),
        *EXPERIENCE_FIRST_RE.finditer(sentence),
    ]
    if matches or NOT_CANDIDATE_RE.search(sentence):
        return matches
    return [
        match
        for match in WORK_YEARS_RE.finditer(sentence)
        if match.group(2)
        or re.search(r"\+|plus|or\s+more", match.group(0), re.IGNORECASE)
        or REQUIREMENT_CUE_RE.search(sentence[: match.start()])
    ]


def years_range_from_text(text: str) -> Optional[YearsRange]:
    """
    Find the range of years of experience that a posting text states.

    A phrase counts when "experience" is next to the years ("3 years of
    experience", "experience: 3 years"), or when it asks for years of work
    ("3+ years building web apps"). Its sentence must not make it optional
    ("preferred", "advantage", "a plus", "bonus", "nice to have"). "1 to 5 years" gives
    (1, 5), "5+ years" gives (5, None), and "up to 2 years" or "less than 2
    years" gives (0, 2). "Preferably 3 years" does not count.
    When the text states several phrases, the one with the largest minimum
    counts.

    Args:
        text: The posting text.

    Returns:
        The minimum and maximum years, or None when the text states none.
    """
    found: List[YearsRange] = []
    for sentence in _sentences(text or ""):
        if OPTIONAL_RE.search(sentence):
            continue
        for match in _years_matches(sentence):
            before = sentence[: match.start()]
            if PREFERABLY_RE.search(before):
                continue
            low = _number(match.group(1))
            high = _number(match.group(2)) if match.group(2) else None
            if UP_TO_RE.search(before):
                low, high = 0.0, low
            found.append((low, high))
    if not found:
        return None
    return max(found, key=lambda item: (item[0], item[1] or 0.0))


def years_from_text(text: str) -> Optional[float]:
    """
    Find the minimum years of experience that a posting text asks for.

    Args:
        text: The posting text.

    Returns:
        The minimum of ``years_range_from_text``, or None when the text
        states no years.
    """
    found = years_range_from_text(text)
    return found[0] if found else None


def is_fresh_grad_friendly(text: str) -> bool:
    """
    Check whether a posting text says that fresh graduates are welcome.

    A sentence counts when it names fresh or recent graduates together with a
    welcome cue ("welcome", "encouraged", "may apply", "considered", "open
    to", "suitable") and has no negation ("not", "never", "need not",
    "n't"). "No experience required" also counts.

    Args:
        text: The posting text.

    Returns:
        True when the posting welcomes fresh graduates.
    """
    for sentence in _sentences(text or ""):
        if NO_EXPERIENCE_RE.search(sentence):
            return True
        if (
            FRESH_SUBJECT_RE.search(sentence)
            and FRESH_CUE_RE.search(sentence)
            and not NEGATION_RE.search(sentence)
        ):
            return True
    return False


def title_invites_graduates(title: str) -> bool:
    """
    Check whether a job title invites fresh graduates.

    Args:
        title: The job title.

    Returns:
        True when the title names graduates, or says that no experience is
        required, and has no negation ("not for fresh graduates").
    """
    if NO_EXPERIENCE_TITLE_RE.search(title or ""):
        return True
    return bool(
        GRADUATE_TITLE_RE.search(title or "") and not NEGATION_RE.search(title or "")
    )


def structured_required_years(job: Any) -> Optional[float]:
    """
    Return the largest structured required years of a job.

    Only ``JobRequirement.years_of_experience`` counts (for example the
    MyCareersFuture minimum years). The job may be any object with a
    ``requirements`` list.

    Args:
        job: The job listing.

    Returns:
        The largest stated years, or None when the job states none.
    """
    years = [
        float(req.years_of_experience)
        for req in getattr(job, "requirements", None) or []
        if getattr(req, "years_of_experience", None) is not None
    ]
    return max(years) if years else None


def job_signal_text(job: Any) -> str:
    """
    Join the text of a job that the signals are read from.

    The full description is used, not the 5000-character API cut.
    Requirements that carry structured ``years_of_experience`` (the
    MyCareersFuture form field) are left out: the years must come from what
    the employer wrote (change F, user decision 2026-11-16).

    Args:
        job: The job listing (title, description, requirements).

    Returns:
        The title, description, and requirement texts, one per line.
    """
    parts = [getattr(job, "title", "") or "", getattr(job, "description", "") or ""]
    parts.extend(
        getattr(req, "text", "") or ""
        for req in getattr(job, "requirements", None) or []
        if getattr(req, "years_of_experience", None) is None
    )
    return "\n".join(parts)


def job_required_years_range(job: Any) -> Optional[YearsRange]:
    """
    Return the range of years that a job's text states, for the job card label.

    Only the text counts; there is no fallback to the form field.

    Args:
        job: The job listing.

    Returns:
        The minimum and maximum years, or None when the text states none.
    """
    return years_range_from_text(job_signal_text(job))


def job_required_years(job: Any) -> Optional[float]:
    """
    Return the minimum years of experience that a job's text asks for.

    The years cap and the run counts read this value. Only the text counts.

    Args:
        job: The job listing.

    Returns:
        The minimum years, or None when the text states none.
    """
    found = job_required_years_range(job)
    return found[0] if found else None


def job_is_fresh_grad_friendly(job: Any) -> bool:
    """
    Check whether a job posting welcomes fresh graduates.

    Args:
        job: The job listing.

    Returns:
        True when the title or the posting text welcomes fresh graduates.
    """
    return title_invites_graduates(
        getattr(job, "title", "") or ""
    ) or is_fresh_grad_friendly(job_signal_text(job))
