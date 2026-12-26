"""The opening sentence of a cover letter.

A small model often starts with praise for the employer ("At Acme, the
commitment to ..."), so the reader does not know which job the letter is for.
``role_opening`` builds the first sentence in code, and ``add_role_opening``
puts it before the text of the model. ``find_abrupt_opening`` checks a letter
that has no such sentence.
"""

from __future__ import annotations

import re
from typing import Iterable, Optional

from .cover_letter_grounding import split_letter_sentences

# The greeting line: "Dear Hiring Manager," or "Dear Ms. Tan:".
_GREETING_RE = re.compile(r"^\s*(?:dear|hello|hi)\b[^\n]*\n", re.IGNORECASE)
# "At Acme" or "At the National Library": a name starts with a capital.
_AT_NAME_RE = re.compile(r"^[Aa]t\s+(?:[Tt]he\s+)?[A-Z]")


def opening_sentence(text: str) -> str:
    """
    Return the first sentence of the letter body.

    Args:
        text: Letter text.

    Returns:
        The first sentence after the greeting line, or "" when there is none.
    """
    body = _GREETING_RE.sub("", text or "", count=1)
    sentences = split_letter_sentences(body)
    return sentences[0].strip() if sentences else ""


def find_abrupt_opening(text: str, companies: Iterable[str] = ()) -> Optional[str]:
    """
    Find an opening sentence that starts with "At <company>".

    Args:
        text: Letter text.
        companies: Known company names. They catch a name that starts with a
            small letter, such as "eBay".

    Returns:
        The opening sentence, or None when the opening is acceptable.
    """
    opening = opening_sentence(text)
    if _AT_NAME_RE.match(opening):
        return opening
    lowered = opening.lower()
    for company in companies:
        name = (company or "").strip().lower()
        if name and re.match(rf"at\s+(?:the\s+)?{re.escape(name)}\b", lowered):
            return opening
    return None


# Text in brackets after a job title, such as "(12-month contract)".
_BRACKET_NOTE_RE = re.compile(r"\s*[(\[][^)\]]*[)\]]")
_COMPANY_SUFFIX_RE = re.compile(
    r"(?:[\s,]*\(?\b(?:pte|ltd|inc|llc|llp|limited|corp|plc)\b\.?\)?)+\s*$",
    re.IGNORECASE,
)
_HEADING_MAX_WORDS = 20
_MAX_DROPPED_SENTENCES = 3
# Private-use characters stand for the company and the title, so that the full
# stops in "Pte. Ltd." do not split a sentence.
_COMPANY_MARK = "\ue000"
_TITLE_MARK = "\ue001"
_APPLICATION_RE = re.compile(
    r"^(?:applying for|i am applying|i'm applying|i am writing|i'm writing|"
    r"i am excited|i'm excited|i am thrilled|i would like to apply)\b",
    re.IGNORECASE,
)
_TARGET_START_RE = re.compile(
    rf"^(?:(?:at|for|as|the|a|an|title:|role:|position:|role of|position of|"
    rf"company:)\s+)*[{_COMPANY_MARK}{_TITLE_MARK}]",
    re.IGNORECASE,
)


def role_opening(title: str, company: str) -> str:
    """
    Build the first sentence of a letter from the job.

    Args:
        title: Job title. Notes in brackets are left out.
        company: Company name.

    Returns:
        "I am applying for the <title> role at <company>.", or "" when the
        title or the company is missing or unknown.
    """
    clean_title = " ".join(_BRACKET_NOTE_RE.sub("", title or "").split())
    clean_company = " ".join((company or "").split())
    if not clean_title or clean_company.lower() in {"", "unknown"}:
        return ""
    return (
        f"I am applying for the {clean_title} role at {clean_company}".rstrip(".") + "."
    )


def plain_company_name(company: str) -> str:
    """
    Return a company name without brackets and legal endings.

    Args:
        company: Company name from the job.

    Returns:
        The short name, or "" when the company is missing or unknown.
    """
    name = " ".join(_BRACKET_NOTE_RE.sub("", company or "").split())
    name = _COMPANY_SUFFIX_RE.sub("", name).strip(" ,")
    return "" if name.lower() == "unknown" else name


def _mask(text: str, name: str, mark: str) -> str:
    """
    Replace each use of a name with a mark.

    Args:
        text: Letter text.
        name: The name to replace. An empty name changes nothing.
        mark: The replacement character.

    Returns:
        The text with the marks.
    """
    if not name:
        return text
    pattern = rf"(?<!\w){re.escape(name)}(?!\w)"
    return re.sub(pattern, lambda _match: mark, text, flags=re.IGNORECASE)


def _drop_restated_start(paragraph: str) -> str:
    """
    Drop the first sentences that only name the job or the employer.

    Args:
        paragraph: The first paragraph, with the names replaced by marks.

    Returns:
        The rest of the paragraph, which can be empty.
    """
    sentences = split_letter_sentences(paragraph)
    dropped = 0
    while dropped < min(len(sentences), _MAX_DROPPED_SENTENCES) and (
        _APPLICATION_RE.match(sentences[dropped])
        or _TARGET_START_RE.match(sentences[dropped])
    ):
        dropped += 1
    return " ".join(sentences[dropped:]) if dropped else paragraph


def add_role_opening(
    text: str, title: str, company: str, employers: Iterable[str] = ()
) -> str:
    """
    Put the app's first sentence before the text of the model.

    Headings and sentences at the start that only name the job or the employer
    are dropped, because the new first sentence says the same. A greeting line
    stays before the new sentence.

    Args:
        text: Letter text from the model.
        title: Job title.
        company: Company name.
        employers: Employers on the CV. When the candidate worked at the target
            company, a sentence that starts with its name can be a CV fact, so
            it stays.

    Returns:
        The letter with the app's first sentence, or the text unchanged when
        there is no title or company, or when nothing else would be left.
    """
    opening = role_opening(title, company)
    if not opening:
        return text
    greeting = _GREETING_RE.match(text)
    body = text[greeting.end() :] if greeting else text
    name = " ".join(company.split())
    is_employer = name.lower() in {item.strip().lower() for item in employers}
    short_name = _COMPANY_SUFFIX_RE.sub("", name)
    masks = [(" ".join(title.split()), _TITLE_MARK)]
    masks.append((" ".join(_BRACKET_NOTE_RE.sub("", title).split()), _TITLE_MARK))
    if not is_employer:
        masks += [(name, _COMPANY_MARK), (short_name, _COMPANY_MARK)]

    paragraphs = [part.strip() for part in re.split(r"\n\s*\n", body) if part.strip()]
    while paragraphs:
        lines = paragraphs[0].split("\n")
        while lines and _is_heading(lines[0]):
            lines = lines[1:]
        first = "\n".join(lines)
        masked = first
        for item, mark in masks:
            masked = _mask(masked, item, mark)
        kept = _drop_restated_start(masked)
        if kept != masked:
            first = kept.replace(_COMPANY_MARK, name).replace(_TITLE_MARK, masks[1][0])
        if first:
            paragraphs = [f"{opening} {first}", *paragraphs[1:]]
            break
        paragraphs = paragraphs[1:]
    if not paragraphs:
        return text
    start = f"{greeting.group(0).strip()}\n\n" if greeting else ""
    return start + "\n\n".join(paragraphs)


def _is_heading(line: str) -> bool:
    """
    Return whether a line at the start is a heading and not a sentence.

    Args:
        line: One line of the letter.

    Returns:
        True for a short line with no full stop, question mark, exclamation
        mark, or comma at its end.
    """
    stripped = line.strip()
    return len(stripped.split()) <= _HEADING_MAX_WORDS and not stripped.endswith(
        (".", "!", "?", ",")
    )
