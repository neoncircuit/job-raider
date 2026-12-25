"""Checked repair for project-employer misattribution, one paragraph at a time.

The misattribution check reads a whole paragraph: an employer named in one
sentence applies to every later project sentence of the same paragraph. So
the repair splits each flagged paragraph into a work paragraph and a project
paragraph, and keeps the split only when the checks pass.
"""

from __future__ import annotations

import re
import time
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

from ..llm.base import Message, MessageType
from ..llm.router import TaskType
from .cover_letter_grounding import flag_project_employer_misattribution
from .cover_letter_validator import (
    HARD_FAIL_ISSUES,
    CoverLetterIssue,
    CoverLetterValidator,
)
from .letter_opening import add_role_opening, role_opening

REPAIR_TEMPERATURE = 0.2
REPAIR_MAX_TOKENS = 600
PARAGRAPH_BREAK = "\n\n"
_PARAGRAPH_SPLIT_RE = re.compile(r"(\n\s*\n)")
_BLOCK_RE = re.compile(r"^\s*\**\s*(WORK|PROJECT)\s*\**\s*:\s*", re.IGNORECASE | re.M)
_EMPTY_BLOCK_VALUES = {"", "none", "n/a", "-"}
_INTERN_WORD_RE = re.compile(r"\binterns?(hips?)?\b", re.IGNORECASE)


@dataclass(frozen=True)
class MisattributionRepairResult:
    """
    The result of one misattribution repair.

    Attributes:
        content: The letter after the repair (the old letter when nothing passed).
        applied: True when the repair ran on at least one finding.
        sentences: Flagged sentences that the repair worked on.
        fixed: Flagged sentences in the paragraphs whose split was kept.
        ms: Time of the repair in milliseconds.
        paragraphs: Flagged paragraphs that the repair worked on.
    """

    content: str
    applied: bool
    sentences: int
    fixed: int
    ms: float
    paragraphs: int = 0


def _normalize(text: str) -> str:
    """
    Collapse white space and lower the case for text comparison.

    Args:
        text: Any text.

    Returns:
        The text in lower case with single spaces.
    """
    return " ".join((text or "").split()).lower()


def _unique_findings(findings: Sequence[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Remove findings with an empty or repeated sentence.

    Args:
        findings: Misattribution findings.

    Returns:
        The findings in input order, one for each sentence.
    """
    unique: List[Dict[str, Any]] = []
    seen: Set[str] = set()
    for finding in findings:
        key = _normalize(str(finding.get("sentence") or ""))
        if key and key not in seen:
            seen.add(key)
            unique.append(finding)
    return unique


def _group_by_paragraph(
    parts: Sequence[str], findings: Sequence[Dict[str, Any]]
) -> Dict[int, List[Dict[str, Any]]]:
    """
    Find the paragraph of each finding.

    Args:
        parts: The letter split with ``_PARAGRAPH_SPLIT_RE``. Even indexes
            are paragraphs, odd indexes are the breaks between them.
        findings: Unique misattribution findings.

    Returns:
        A map from paragraph index to the findings in that paragraph.
        A finding whose sentence is in no paragraph is left out.
    """
    groups: Dict[int, List[Dict[str, Any]]] = {}
    for finding in findings:
        sentence = _normalize(str(finding.get("sentence") or ""))
        for index in range(0, len(parts), 2):
            if sentence in _normalize(parts[index]):
                groups.setdefault(index, []).append(finding)
                break
    return groups


def _employer_names(profile: Any) -> List[str]:
    """
    Return the employer names of the profile, with and without a bracket part.

    Args:
        profile: Candidate profile.

    Returns:
        Employer names, for example ``Acme Securities`` and ``ACS`` for
        ``Acme Securities (ACS)``.
    """
    names: List[str] = []
    for employer in getattr(profile, "experience", []) or []:
        company = str(getattr(employer, "company", "") or "").strip()
        if not company:
            continue
        candidates = [company, re.sub(r"\([^()]*\)", "", company).strip(" ,-.")]
        candidates.extend(re.findall(r"\(([^()]+)\)", company))
        for name in candidates:
            name = name.strip()
            if len(name) >= 3 and name not in names:
                names.append(name)
    return names


def _build_messages(
    content: str,
    paragraph: str,
    findings: Sequence[Dict[str, Any]],
    employers: Sequence[str],
) -> List[Message]:
    """
    Build the prompt that splits one flagged paragraph.

    Args:
        content: The whole letter, for context.
        paragraph: The flagged paragraph.
        findings: Findings in that paragraph, with project and employer names.
        employers: Every employer name of the profile.

    Returns:
        System and user messages for the repair call.
    """
    projects = sorted(
        {str(finding.get("project") or "").strip() for finding in findings} - {""}
    )
    project_phrase = projects[0] if len(projects) == 1 else "<project>"
    system = (
        "You edit one cover-letter paragraph. Projects are the candidate's own "
        "personal or academic work, not work done at a job. Never add facts, "
        "tools, numbers, or employers."
    )
    user = (
        "COVER LETTER (context only):\n"
        f"{content}\n\n"
        "PARAGRAPH TO SPLIT:\n"
        f"{paragraph}\n\n"
        f"PROJECTS IN THIS PARAGRAPH: {', '.join(projects) or 'the project'}\n"
        f"EMPLOYERS: {', '.join(employers) or 'none'}\n\n"
        "Split the paragraph into two parts.\n"
        "WORK: the sentences about the job, with every mention of the projects "
        "removed. Write NONE if nothing is left.\n"
        "PROJECT: the project sentences, written as the candidate's own personal "
        "or academic work. Do not name an employer from the list. Do not use the "
        "words intern or internship. Do not write a project as a workplace, for "
        f'example "at {project_phrase}". Keep only facts that the paragraph already '
        "states.\n"
        "Answer in exactly this form and write nothing else:\n"
        "WORK: ...\n"
        "PROJECT: ..."
    )
    return [
        Message(role=MessageType.SYSTEM, content=system),
        Message(role=MessageType.USER, content=user),
    ]


def _parse_answer(text: str) -> Optional[Tuple[str, str]]:
    """
    Parse the WORK and PROJECT blocks of the model answer.

    Args:
        text: Raw model answer.

    Returns:
        ``(work, project)`` with single spaces. ``work`` is empty for NONE.
        None when a block is missing or repeated, or the project is empty.
    """
    markers = list(_BLOCK_RE.finditer(text or ""))
    labels = [marker.group(1).upper() for marker in markers]
    if sorted(labels) != ["PROJECT", "WORK"]:
        return None
    blocks: Dict[str, str] = {}
    for position, marker in enumerate(markers):
        end = markers[position + 1].start() if position + 1 < len(markers) else None
        value = " ".join((text[marker.end() : end] or "").split()).strip('"').strip()
        blocks[marker.group(1).upper()] = value
    work = blocks["WORK"]
    project = blocks["PROJECT"]
    if work.lower().strip(".") in _EMPTY_BLOCK_VALUES:
        work = ""
    if project.lower().strip(".") in _EMPTY_BLOCK_VALUES:
        return None
    return work, project


def _project_block_is_clean(project: str, employers: Sequence[str]) -> bool:
    """
    Return True when the project block names no employer and no internship.

    Args:
        project: The new project paragraph.
        employers: Every employer name of the profile.

    Returns:
        True when the block is free of employer names and intern words.
    """
    if _INTERN_WORD_RE.search(project):
        return False
    lowered = _normalize(project)
    return not any(
        re.search(rf"(?<![a-z0-9]){re.escape(_normalize(name))}(?![a-z0-9])", lowered)
        for name in employers
    )


def _default_selection(profile: Any) -> Any:
    """
    Build a selection that lists every profile project, for validation only.

    Args:
        profile: Candidate profile.

    Returns:
        A ``SelectionOutput`` with all projects selected.
    """
    from .selector import SelectionOutput

    return SelectionOutput(
        selected_projects=[
            {"name": str(project.name), "reason": "Personal project"}
            for project in getattr(profile, "projects", []) or []
        ],
        keywords_to_emphasize=[],
        key_achievements=[],
        summary_suggestion="",
        raw_response="",
    )


def _hard_fail_issues(
    content: str, profile: Any, job: Any, selection: Any
) -> Set[CoverLetterIssue]:
    """
    Validate a letter text without an LLM and return its hard-fail issues.

    Args:
        content: Letter text.
        profile: Candidate profile.
        job: Target job.
        selection: Selection used by the deterministic validation.

    Returns:
        The hard-fail issues of the letter.
    """
    from .cover_letter_writer import GeneratedCoverLetter

    letter = GeneratedCoverLetter(
        content=content,
        highlighted_experiences=[],
        word_count=len(content.split()),
        model_used="repair-check",
    )
    validation = CoverLetterValidator(llm_router=None, strict_mode=False).validate(
        letter, job, profile, selection
    )
    return {issue for issue in validation.issues if issue in HARD_FAIL_ISSUES}


def _split_passes(trial: str, new_paragraph: str, profile: Any, job: Any) -> bool:
    """
    Return True when no misattribution finding is in the new paragraphs.

    Args:
        trial: The whole letter with the split paragraph.
        new_paragraph: The work and project paragraphs as one text.
        profile: Candidate profile.
        job: Target job.

    Returns:
        True when the detector finds nothing in the new text.
    """
    new_text = _normalize(new_paragraph)
    return not any(
        _normalize(str(item.get("sentence") or "")) in new_text
        for item in flag_project_employer_misattribution(trial, profile, job)
    )


def repair_misattributed_sentences(
    router: Any,
    content: str,
    findings: Sequence[Dict[str, Any]],
    profile: Any,
    job: Any,
    model: Optional[str] = None,
    selection: Any = None,
    before_issues: Optional[Sequence[Any]] = None,
) -> MisattributionRepairResult:
    """
    Split each misattributed paragraph into a work paragraph and a project
    paragraph, and keep a split only when the checks pass.

    One LLM call is made for each flagged paragraph. A split is kept when the
    project paragraph names no employer and no internship, the detector finds
    no misattribution in the new paragraphs, and the whole letter has no
    hard-fail issue that was not there before. Otherwise the old paragraph
    stays.

    The app's first sentence is taken out of the paragraph before the call and
    put back after it, so that the model cannot drop it.

    Args:
        router: LLM router for the cover-letter writing task.
        content: The full content after a failed grounding rewrite.
        findings: Misattribution findings with sentence, project, and employer.
        profile: Candidate profile used for revalidation.
        job: Target job used for revalidation.
        model: Optional model override.
        selection: Optional selection used by deterministic validation.
        before_issues: Optional hard-fail issues already present before repair.

    Returns:
        A repair result with the checked content and counts.
    """
    started = time.perf_counter()
    unique = _unique_findings(findings)
    if not unique:
        return MisattributionRepairResult(content, False, 0, 0, 0.0)

    parts = _PARAGRAPH_SPLIT_RE.split(content)
    groups = _group_by_paragraph(parts, unique)
    employers = _employer_names(profile)
    selection = selection if selection is not None else _default_selection(profile)
    if before_issues is not None:
        before_hard = set(before_issues)
    else:
        before_hard = _hard_fail_issues(content, profile, job, selection)

    opening = role_opening(job.title, job.company)
    fixed = 0
    for index, paragraph_findings in groups.items():
        paragraph = parts[index]
        has_opening = bool(opening) and paragraph.startswith(opening)
        if has_opening:
            paragraph = paragraph[len(opening) :].strip()
        try:
            response = router.generate(
                messages=_build_messages(
                    "".join(parts),
                    paragraph,
                    paragraph_findings,
                    employers,
                ),
                task_type=TaskType.COVER_LETTER_WRITING,
                model=model,
                temperature=REPAIR_TEMPERATURE,
                max_tokens=REPAIR_MAX_TOKENS,
                think=False,
            )
            answer = _parse_answer(getattr(response, "content", ""))
        except Exception:
            answer = None
        if answer is None:
            continue
        work, project = answer
        if not _project_block_is_clean(project, employers):
            continue
        new_paragraph = PARAGRAPH_BREAK.join(part for part in (work, project) if part)
        if has_opening:
            new_paragraph = add_role_opening(
                new_paragraph, job.title, job.company, employers
            )
        trial_parts = list(parts)
        trial_parts[index] = new_paragraph
        trial = "".join(trial_parts)
        if not _split_passes(trial, new_paragraph, profile, job):
            continue
        if _hard_fail_issues(trial, profile, job, selection) - before_hard:
            continue
        parts = trial_parts
        fixed += len(paragraph_findings)

    ms = round((time.perf_counter() - started) * 1000, 1)
    return MisattributionRepairResult(
        content="".join(parts),
        applied=True,
        sentences=len(unique),
        fixed=fixed,
        ms=ms,
        paragraphs=len(groups),
    )
