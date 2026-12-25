"""Removal of padding from modern cover letters, without a model call.

A small model fills a letter with sentences that say nothing about the
candidate ("This experience aligns closely with the needs of your team").
``remove_padding`` removes the sentences and the trailing clauses that give no
new fact from the CV. It can only delete text, so it cannot add a false claim.
"""

from __future__ import annotations

import re
from typing import FrozenSet, List, Set, Tuple

from ..models.user_profile import UserProfile
from .cover_letter_grounding import significant_words

# The step stops when the letter would have fewer words or paragraphs.
MIN_LETTER_WORDS = 100
MIN_LETTER_PARAGRAPHS = 3
_MIN_HEAD_WORDS = 6
_STEM_LENGTH = 5
PARAGRAPH_BREAK = "\n\n"
# Private-use characters stand for company names, so that the full stops in
# "Pte. Ltd." do not split a sentence.
_FIRST_MARK = 0xE100

SENTENCE_RE = re.compile(r"(?<=[.!?])\s+(?=[\"'A-Z\u201c\ue100-\uefff])")
_LINK_RE = re.compile(r"https?://|www\.|\S@\S")
# Phrases that link a fact to the job or praise the candidate.
_CONNECTING_RE = re.compile(
    r"\b(?:align\w*|relevant|applicable|relates? to|similar to|mirrors?|"
    r"valuable|crucial|critical|essential|well-suited|equipped|prepar\w+ me|"
    r"demonstrat\w+|highlight\w*|showcas\w+|underscor\w+|exemplif\w+|honed|"
    r"reinforc\w+|proficien\w+|ability to|capability)\b",
    re.IGNORECASE,
)
_TAIL_RE = re.compile(
    r",\s+(?:(?:and|thereby|thus|further|significantly|directly)\s+)*(?:which\b|"
    r"an? (?:\w+ )?(?:skill|aspect|practice|quality|technology|approach)\b|"
    r"(?:align|demonstrat|showcas|highlight|underscor|reinforc|ensur|enhanc|"
    r"improv|prepar|enabl|prov|mirror|reflect|contribut|mak)ing\b)",
    re.IGNORECASE,
)
_NEW_SUBJECT_RE = re.compile(r",\s+(?:I|my)\b")
# Words that are on most CVs and in most padding, so they prove nothing.
_COMMON_WORDS = (
    "ability applied built create develop engineer engineering experience "
    "implement improve skill software system team using worked"
)


def _stems(text: str) -> Set[str]:
    """
    Reduce a text to the starts of its significant words and its numbers.

    Args:
        text: Any text.

    Returns:
        Word starts, so that "validated" and "validation" are the same, and
        each number as written.
    """
    words = (word.strip(".,-+/#") for word in significant_words(text))
    numbers = re.findall(r"\d+(?:[.,]\d+)*", text or "")
    return {word[:_STEM_LENGTH] for word in words if word} | set(numbers)


_COMMON_STEMS: FrozenSet[str] = frozenset(_stems(_COMMON_WORDS))


def _fact_stems(profile: UserProfile, extra_facts: str) -> FrozenSet[str]:
    """
    Collect the words of the CV that count as facts in a letter.

    Args:
        profile: Candidate profile.
        extra_facts: Other verified text, such as the company brief.

    Returns:
        The word starts of the CV without the common words.
    """
    parts: List[str] = [profile.summary or "", extra_facts]
    parts += [skill.name for skill in profile.skills]
    for job in profile.experience:
        parts += [job.title, job.company, job.description or ""]
        parts += [*job.highlights, *job.technologies]
    for project in profile.projects:
        parts += [project.name, project.description or ""]
        parts += [*project.highlights, *project.technologies]
    for item in profile.education:
        parts += [item.degree or "", item.school or "", item.description or ""]
        parts += [*(item.honors or []), *(item.coursework or [])]
    return frozenset(_stems(" ".join(part for part in parts if part))) - _COMMON_STEMS


def _first_named(text: str, before: str, names: List[str]) -> bool:
    """
    Return whether a text names a project or an employer for the first time.

    Args:
        text: A sentence.
        before: The letter text that comes before it.
        names: The projects and the employers on the CV.

    Returns:
        True when a name is in the sentence and not in the text before it.
        The next sentences ("This service ...") need such a sentence.
    """
    lowered, earlier = text.lower(), before.lower()
    return any(name in lowered and name not in earlier for name in names)


def mask_names(text: str, names: List[str]) -> Tuple[str, List[Tuple[str, str]]]:
    """
    Replace the names that contain a full stop with one character each.

    Args:
        text: Letter text.
        names: The target company and the employers on the CV.

    Returns:
        The masked text, and the marks with their names.
    """
    marks: List[Tuple[str, str]] = []
    for name in sorted({item for item in names if "." in item}, key=len, reverse=True):
        mark = chr(_FIRST_MARK + len(marks))
        text = text.replace(name, mark)
        marks.append((mark, name))
    return text, marks


def unmask_names(text: str, marks: List[Tuple[str, str]]) -> str:
    """
    Put the names back in place of their marks.

    Args:
        text: Text from ``mask_names``.
        marks: The marks with their names.

    Returns:
        The text with the names.
    """
    for mark, name in marks:
        text = text.replace(mark, name)
    return text


def _is_padding(text: str, new_facts: Set[str]) -> bool:
    """
    Return whether a sentence or clause gives nothing new from the CV.

    Args:
        text: The sentence or the clause.
        new_facts: Its CV words and numbers that the letter has not used yet.

    Returns:
        True when there is no new fact, or when a phrase that links to the job
        or praises the candidate comes with one CV word and no number.
    """
    if _LINK_RE.search(text):
        return False
    if not new_facts:
        return True
    has_number = any(fact[0].isdigit() for fact in new_facts)
    return len(new_facts) == 1 and not has_number and bool(_CONNECTING_RE.search(text))


def _new_facts(text: str, facts: FrozenSet[str], seen: Set[str]) -> Set[str]:
    """
    Find the CV words and the numbers that a text uses for the first time.

    A number counts also when it is not on the CV. The proofread must report a
    false figure, so this step must not hide it.

    Args:
        text: A sentence or clause.
        facts: The word starts of the CV.
        seen: The word starts that the letter has used already.

    Returns:
        The new word starts and numbers.
    """
    return {
        stem
        for stem in _stems(text)
        if stem not in seen and (stem in facts or stem[0].isdigit())
    }


def _trim_tail(sentence: str, facts: FrozenSet[str], seen: Set[str]) -> str:
    """
    Remove a trailing clause that gives nothing new.

    Args:
        sentence: One sentence.
        facts: The word starts of the CV.
        seen: The word starts that the letter has used before this sentence.

    Returns:
        The sentence without the clause, or the sentence unchanged.
    """
    for match in _TAIL_RE.finditer(sentence):
        head, tail = sentence[: match.start()], sentence[match.start() :]
        if len(head.split()) < _MIN_HEAD_WORDS or _NEW_SUBJECT_RE.search(tail):
            continue
        if _is_padding(tail, _new_facts(tail, facts, seen | _stems(head))):
            return head.rstrip(" ,;") + "."
    return sentence


def remove_padding(
    text: str,
    profile: UserProfile,
    company: str,
    opening: str = "",
    extra_facts: str = "",
) -> str:
    """
    Remove the sentences and clauses of a letter that give no new CV fact.

    The app's first sentence, the last paragraph, and sentences with a link
    are not changed. The step stops before the letter has fewer than
    ``MIN_LETTER_WORDS`` words or ``MIN_LETTER_PARAGRAPHS`` paragraphs.

    Args:
        text: Letter text.
        profile: Candidate profile.
        company: Target company.
        opening: The first sentence that the app wrote, if any.
        extra_facts: Other verified text, such as the company brief.

    Returns:
        The letter without the padding.
    """
    start = text.find(opening) + len(opening) if opening and opening in text else 0
    names = [company, *(job.company for job in profile.experience)]
    body, marks = mask_names(text[start:], names)
    paragraphs = body.split(PARAGRAPH_BREAK)
    facts = _fact_stems(profile, extra_facts)
    seen: Set[str] = set()
    words_left = len(text.split())
    paragraphs_left = sum(bool(item.strip()) for item in paragraphs)

    # A masked employer name is matched by its mark.
    masked = {name: mark for mark, name in marks}
    cv_names = [job.company for job in profile.experience]
    cv_names += [project.name for project in profile.projects]
    cv_names = [masked.get(name, name).lower() for name in cv_names if name]

    kept_paragraphs: List[str] = []
    for paragraph in paragraphs[:-1]:
        sentences = SENTENCE_RE.split(paragraph.strip())
        kept: List[str] = []
        for position, sentence in enumerate(sentences):
            is_last_chance = not kept and position == len(sentences) - 1
            length = len(sentence.split())
            before = " ".join([*kept_paragraphs, *kept])
            can_drop = (
                words_left - length >= MIN_LETTER_WORDS
                and not (is_last_chance and paragraphs_left <= MIN_LETTER_PARAGRAPHS)
                and not _first_named(sentence, before, cv_names)
            )
            if can_drop and _is_padding(sentence, _new_facts(sentence, facts, seen)):
                words_left -= length
                continue
            trimmed = _trim_tail(sentence, facts, seen)
            cut = length - len(trimmed.split())
            if words_left - cut >= MIN_LETTER_WORDS:
                sentence = trimmed
                words_left -= cut
            kept.append(sentence)
            seen |= _stems(sentence)
        if kept:
            kept_paragraphs.append(" ".join(kept))
        elif paragraph.strip():
            paragraphs_left -= 1

    result = PARAGRAPH_BREAK.join([*kept_paragraphs, paragraphs[-1].strip()])
    result = unmask_names(result, marks)
    if not start:
        return result
    gap = " " if text[start : start + 1] == " " else PARAGRAPH_BREAK
    return f"{text[:start]}{gap}{result}" if result else text[:start]
