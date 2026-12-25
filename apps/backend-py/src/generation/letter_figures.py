"""Removal of figures that are not on the CV, without a model call.

A small model sometimes invents a result ("reduced review time by 30%").
``remove_unsupported_figures`` removes each clause or sentence with a number
that the CV does not have. It compares numbers only. It cannot see that a
number from the CV is used for the wrong fact.
"""

from __future__ import annotations

import re
from typing import List, Set, Tuple

from ..models.user_profile import UserProfile
from .letter_padding import PARAGRAPH_BREAK, SENTENCE_RE, mask_names, unmask_names

CLOSING_SENTENCE = "I would welcome a conversation about the role."
_MIN_HEAD_WORDS = 6

# A figure is its value and its kind: "%", "x" (times), or "" (all others).
Figure = Tuple[float, str]

_WORD_VALUES = {
    "five": 5,
    "ten": 10,
    "fifteen": 15,
    "twenty": 20,
    "thirty": 30,
    "forty": 40,
    "fifty": 50,
    "sixty": 60,
    "seventy": 70,
    "eighty": 80,
    "ninety": 90,
    "hundred": 100,
}
_SCALES = {"k": 1e3, "thousand": 1e3, "m": 1e6, "million": 1e6, "billion": 1e9}
# "GPT-4" and "S3" are names, not figures, so a letter before the number stops
# the match.
_FIGURE_RE = re.compile(
    r"(?<![A-Za-z_\d.,])(?<![A-Za-z]-)"
    r"(?P<number>\d+(?:,\d{3})*(?:\.\d+)?)"
    r"(?:\s*(?P<scale>thousand|million|billion|[kKM])\b)?"
    r"(?P<kind>\s*%|[\s-]*percent(?:age)?\b|\s*x\b|[\s-]*times\b|-?fold\b)?"
)
_WORD_FIGURE_RE = re.compile(
    rf"\b(?P<word>{'|'.join(_WORD_VALUES)})"
    r"(?P<kind>\s*%|[\s-]*percent(?:age)?\b|[\s-]*times\b|-?fold\b)",
    re.IGNORECASE,
)
# "from 70 to 82%": the first number is a percentage also.
_RANGE_RE = re.compile(
    r"(\d+(?:\.\d+)?)(\s*(?:-|\u2013|to)\s*\d+(?:\.\d+)?\s*(?:%|percent))",
    re.IGNORECASE,
)
# The proofread compares "5 years" with the dates of the CV.
_YEARS_RE = re.compile(
    r"\b\d+(?:\.\d+)?\s*\+?[\s-]*(?:years?|months?)\b", re.IGNORECASE
)
# A result with no number: "from weeks to days", "doubled".
_UNIT = r"(?:seconds|minutes|hours|days|weeks|months)"
_WORD_RESULT_RE = re.compile(
    rf"\bfrom (?:\w+ )?{_UNIT} to (?:\w+ )?{_UNIT}\b"
    r"|\b(?:doubl|tripl|quadrupl|halv)(?:ed|ing)\b",
    re.IGNORECASE,
)
_CONTACT_RE = re.compile(r"https?://|www\.|\S@\S")
_FIRST_PERSON_RE = re.compile(r"\b(?:I|my|me|our|we)\b", re.IGNORECASE)
_TAIL_RE = re.compile(r",\s+(?:(?:and|thereby|thus)\s+)?(?:which|\w+ing)\b")


def _figures(text: str) -> Set[Figure]:
    """
    Find the figures in a text.

    Args:
        text: CV or letter text.

    Returns:
        The values with their kinds. "10k" and "10,000" are the same figure.
    """
    text = _RANGE_RE.sub(r"\1%\2", text)
    found: Set[Figure] = set()
    for match in _FIGURE_RE.finditer(text):
        value = float(match["number"].replace(",", ""))
        value *= _SCALES.get((match["scale"] or "").lower(), 1)
        found.add((value, _kind(match["kind"])))
    for match in _WORD_FIGURE_RE.finditer(text):
        found.add((float(_WORD_VALUES[match["word"].lower()]), _kind(match["kind"])))
    return found


def _kind(text: str | None) -> str:
    """
    Normalize the word or sign after a number.

    Args:
        text: For example "%", " percent", "x", "-fold", or None.

    Returns:
        "%", "x", or "".
    """
    clean = (text or "").strip(" -").lower()
    if not clean:
        return ""
    return "%" if clean[0] in "%p" else "x"


def _cv_text(profile: UserProfile) -> str:
    """
    Join the CV fields that can hold a number.

    Args:
        profile: Candidate profile.

    Returns:
        One text with a line for each field.
    """
    parts: List[object] = [profile.summary, profile.contact.phone]
    parts += [skill.name for skill in profile.skills]
    for job in profile.experience:
        parts += [job.title, job.company, job.description]
        parts += [*job.highlights, *job.technologies]
    for project in profile.projects:
        parts += [project.name, project.description]
        parts += [*project.highlights, *project.technologies]
    for item in profile.education:
        parts += [item.degree, item.school, item.description, item.gpa]
        parts += [*(item.honors or []), *(item.coursework or [])]
    parts += [item.name for item in profile.certifications]
    dates = [
        day for job in profile.experience for day in (job.start_date, job.end_date)
    ]
    dates += [day for p in profile.projects for day in (p.start_date, p.end_date)]
    dates += [day for e in profile.education for day in (e.start_date, e.end_date)]
    parts += [day.year for day in dates if day]
    parts += [
        item.issue_date.year for item in profile.certifications if item.issue_date
    ]
    return "\n".join(str(part) for part in parts if part)


def _is_supported(text: str, cv_text: str, job_text: str) -> bool:
    """
    Return whether each figure of a text has a source.

    Args:
        text: A sentence or a clause.
        cv_text: The CV text.
        job_text: The job post and the company brief. They support a figure
            only in a sentence that is not about the candidate.

    Returns:
        True when all figures are on the CV, or when there is no figure.
    """
    if _CONTACT_RE.search(text):
        return True
    known = _figures(cv_text)
    if not _FIRST_PERSON_RE.search(text):
        known |= _figures(job_text)
    if _figures(_YEARS_RE.sub(" ", text)) - known:
        return False
    lowered = cv_text.lower()
    return all(
        match.group(0).lower() in lowered for match in _WORD_RESULT_RE.finditer(text)
    )


def _supported_part(sentence: str, cv_text: str, job_text: str) -> str:
    """
    Keep the part of a sentence whose figures are on the CV.

    Args:
        sentence: One sentence.
        cv_text: The CV text.
        job_text: The job post and the company brief.

    Returns:
        The sentence, the sentence without its last clauses, or "".
    """
    if _is_supported(sentence, cv_text, job_text):
        return sentence
    for match in reversed(list(_TAIL_RE.finditer(sentence))):
        head = sentence[: match.start()]
        if len(head.split()) >= _MIN_HEAD_WORDS and _is_supported(
            head, cv_text, job_text
        ):
            return head + "."
    return ""


def remove_unsupported_figures(
    text: str,
    profile: UserProfile,
    company: str,
    opening: str = "",
    job_text: str = "",
) -> str:
    """
    Remove the clauses and sentences with a figure that is not on the CV.

    The app's first sentence is not changed. When the last paragraph would be
    empty, a neutral request for a conversation replaces it.

    Args:
        text: Letter text.
        profile: Candidate profile.
        company: Target company.
        opening: The first sentence that the app wrote, if any.
        job_text: The job post and the verified company brief.

    Returns:
        The letter without the unsupported figures.
    """
    cv_text = _cv_text(profile)
    names = [company, *(job.company for job in profile.experience)]
    masked, marks = mask_names(text, names)
    masked_opening, _ = mask_names(opening, names)
    paragraphs = masked.split(PARAGRAPH_BREAK)
    result: List[str] = []
    for paragraph in paragraphs:
        start = ""
        if masked_opening and paragraph.startswith(masked_opening):
            start, paragraph = masked_opening, paragraph[len(masked_opening) :]
        sentences = SENTENCE_RE.split(paragraph.strip())
        parts = [_supported_part(item, cv_text, job_text) for item in sentences]
        if parts == sentences:
            kept = f"{start}{paragraph}"
        else:
            kept = " ".join(part for part in (start, *parts) if part)
        result.append(kept)
    if len(result) > 1 and paragraphs[-1].strip() and not result[-1]:
        result[-1] = CLOSING_SENTENCE
    return unmask_names(PARAGRAPH_BREAK.join(p for p in result if p.strip()), marks)
