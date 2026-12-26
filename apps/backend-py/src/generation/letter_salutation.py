"""The greeting and the sign-off of a modern cover letter.

The model is told not to write them. The app adds them in code as the last
step, after the proofread and the clean-up, so no other step can change them
and the model cannot get the company or the name wrong.
"""

from __future__ import annotations

import re

from .letter_opening import plain_company_name

SIGN_OFF = "Yours sincerely,"

_GREETING_LINE_RE = re.compile(r"^\s*(?:dear|hello|hi)\b[^\n]*,[ \t]*\n", re.IGNORECASE)
_SIGN_OFF_LINE_RE = re.compile(
    r"(?:(?:yours\s+)?sincerely|(?:best|kind|warm)?\s*regards|"
    r"yours\s+(?:faithfully|truly)|best)\s*[,.]?",
    re.IGNORECASE,
)


def letter_greeting(company: str) -> str:
    """
    Build the greeting line from the company name.

    Args:
        company: Company name. A legal ending such as "Pte. Ltd." and notes in
            brackets are left out.

    Returns:
        "Dear <company> Hiring Team,", or "Dear Hiring Team," when the company
        is missing or unknown.
    """
    name = plain_company_name(company)
    return f"Dear {name} Hiring Team," if name else "Dear Hiring Team,"


def add_salutation(text: str, company: str, candidate_name: str) -> str:
    """
    Put the greeting before the letter and the sign-off after it.

    A greeting, a sign-off line, and a name line that the model wrote are
    replaced. All other text stays.

    Args:
        text: Letter text.
        company: Company name of the job.
        candidate_name: Full name from the profile.

    Returns:
        The letter with one greeting, one sign-off, and the name.
    """
    name = " ".join((candidate_name or "").split())
    lines = _GREETING_LINE_RE.sub("", text, count=1).split("\n")
    kept = [
        line
        for line in lines
        if not _SIGN_OFF_LINE_RE.fullmatch(line.strip())
        and not (name and line.strip().lower() == name.lower())
    ]
    body = re.sub(r"\n{3,}", "\n\n", "\n".join(kept)).strip()
    closing = f"{SIGN_OFF}\n{name}" if name else SIGN_OFF
    return f"{letter_greeting(company)}\n\n{body}\n\n{closing}"
