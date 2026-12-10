"""First-person voice check and section-label cleanup for cover letters.

A small model sometimes copies the prompt structure into the letter as
labels ("**Concrete Hook:**"), or writes about the candidate by name.
``remove_section_labels`` removes the labels without a model call, and
``flag_third_person_sentences`` finds the body sentences that name the
candidate.
"""

from __future__ import annotations

import re
from typing import List

from .cover_letter_grounding import split_letter_sentences

# A line that is only a label: a bold label, a markdown heading, or a short
# phrase that ends with a colon ("Call to Action:").
_LABEL_LINE_RE = re.compile(
    r"^[ \t]*(?:"
    r"\*\*[^*\n]{1,60}\*\*[ \t]*:?"
    r"|__[^_\n]{1,60}__[ \t]*:?"
    r"|#{1,6}[ \t]+[^\n]{1,60}"
    r"|(?:[A-Za-z0-9&/'-]+[ \t]+){0,4}[A-Za-z0-9&/'-]+:"
    r")[ \t]*$",
    re.MULTILINE,
)
_BOLD_RE = re.compile(r"\*\*|__")
_EXTRA_BREAKS_RE = re.compile(r"\n[ \t]*\n(?:[ \t]*\n)+")

# The sign-off line ends the letter body.
_SIGN_OFF_RE = re.compile(
    r"^[ \t]*(?:sincerely|best regards|kind regards|warm regards|regards|"
    r"yours sincerely|yours faithfully|yours truly|best|thank you)[ \t]*[,.!]?[ \t]*$",
    re.IGNORECASE | re.MULTILINE,
)
_MY_NAME_IS_RE = re.compile(r"\bmy name is\b", re.IGNORECASE)
# A closing contact line: an email address, a URL, a phone number, or a
# labelled contact field ("Email: ...").
_CONTACT_LINE_RE = re.compile(
    r"^[ \t]*(?:(?:email|e-mail|phone|mobile|tel|linkedin|github|website)[ \t]*:.*"
    r"|\S+@\S+\.\S+|(?:https?://|www\.)\S+|\+?[\d ()-]{7,})[ \t]*$",
    re.IGNORECASE,
)
_THE_CANDIDATE_RE = re.compile(r"\bthe candidate\b", re.IGNORECASE)


def remove_section_labels(text: str) -> str:
    """
    Remove section-label lines and bold markdown from a cover letter.

    A line that is only a label (``**Concrete Hook:**``, ``# Hook``, or a
    phrase of at most 5 words that ends with a colon) is removed. ``**`` and
    ``__`` markers that are left in sentences are removed, and the words
    stay. The greeting and the sign-off end with a comma, so they stay.

    Args:
        text: Generated or rewritten letter text.

    Returns:
        The letter without label lines and bold markers.
    """
    without_labels = _LABEL_LINE_RE.sub("", text or "")
    without_bold = _BOLD_RE.sub("", without_labels)
    collapsed = _EXTRA_BREAKS_RE.sub("\n\n", without_bold)
    return "\n".join(line.rstrip() for line in collapsed.split("\n")).strip()


def letter_body(text: str) -> str:
    """
    Return the letter text before the sign-off line.

    Args:
        text: Letter text.

    Returns:
        The text before "Sincerely," or a similar line, or all the text when
        there is no sign-off line.
    """
    match = _SIGN_OFF_RE.search(text or "")
    return (text or "")[: match.start()] if match else (text or "")


def remove_closing_signature(text: str, candidate_name: str) -> str:
    """
    Remove a closing name line and the contact lines under it.

    Some letters have no sign-off line and end with the candidate's name and
    contact details. These lines are a signature, not body sentences.

    Args:
        text: Letter text.
        candidate_name: The candidate's full name from the profile.

    Returns:
        The text without the closing signature, or the text unchanged when the
        last lines are not a name line and contact lines.
    """
    lines = (text or "").rstrip().split("\n")
    names = {
        " ".join((candidate_name or "").lower().split()),
        (candidate_name or "").strip().split(" ")[0].lower(),
    } - {""}
    end = len(lines)
    while end > 0 and _CONTACT_LINE_RE.match(lines[end - 1]):
        end -= 1
    if end > 0 and " ".join(lines[end - 1].lower().strip(" .,").split()) in names:
        return "\n".join(lines[: end - 1])
    return text or ""


def flag_third_person_sentences(text: str, candidate_name: str) -> List[str]:
    """
    Find body sentences that speak about the candidate in the third person.

    A sentence counts when it contains the candidate's first name, full name,
    or the words "the candidate". A sentence with "my name is" or "I am
    <first name>" does not count, and a line that is only the name does not
    count. The sign-off and the name under it are not part of the body, and
    neither is a closing name line with contact lines under it.

    Args:
        text: Letter text.
        candidate_name: The candidate's full name from the profile.

    Returns:
        The matching sentences, in letter order.
    """
    first_name = (candidate_name or "").strip().split(" ")[0]
    name_re = (
        re.compile(rf"(?<![A-Za-z]){re.escape(first_name)}(?![A-Za-z])")
        if len(first_name) >= 2
        else None
    )
    name_only = {
        " ".join((candidate_name or "").lower().split()),
        first_name.lower(),
    }
    i_am_name_re = (
        re.compile(
            rf"\bI(?:\s+am|'m|’m)\s+{re.escape(first_name)}(?![A-Za-z])",
            re.IGNORECASE,
        )
        if len(first_name) >= 2
        else None
    )
    body = remove_closing_signature(letter_body(text), candidate_name)
    found: List[str] = []
    for sentence in split_letter_sentences(body):
        if _MY_NAME_IS_RE.search(sentence) or (
            i_am_name_re is not None and i_am_name_re.search(sentence)
        ):
            continue
        if " ".join(sentence.lower().strip(" .,").split()) in name_only:
            continue
        if _THE_CANDIDATE_RE.search(sentence) or (
            name_re is not None and name_re.search(sentence)
        ):
            found.append(sentence)
    return found
