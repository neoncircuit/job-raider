"""Checked repair for project-employer misattribution sentences."""

from __future__ import annotations

import re
import time
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Sequence

from ..llm.base import Message, MessageType
from ..llm.router import TaskType
from .cover_letter_grounding import flag_project_employer_misattribution
from .cover_letter_validator import HARD_FAIL_ISSUES, CoverLetterValidator

REPAIR_TEMPERATURE = 0.2
REPAIR_MAX_TOKENS = 600
ANSWER_LINE = re.compile(r"^\s*(\d+)\s*[.)]\s*(.+?)\s*$")


@dataclass(frozen=True)
class MisattributionRepairResult:
    """The result of one misattribution sentence repair."""

    content: str
    applied: bool
    sentences: int
    fixed: int
    ms: float


def _build_messages(
    content: str,
    findings: Sequence[Dict[str, Any]],
) -> List[Message]:
    """
    Build a low-temperature prompt for numbered misattributed sentences.

    Args:
        content: Cover-letter text that contains the misattributed sentences.
        findings: Misattribution findings with project and employer names.

    Returns:
        System and user messages for the repair call.
    """
    lines = []
    for index, finding in enumerate(findings, start=1):
        project = finding.get("project") or "the personal project"
        employer = finding.get("employer") or "the employer"
        sentence = finding.get("sentence") or ""
        lines.append(
            f"{index}. Sentence: {sentence}\n"
            f"   Project: {project}\n"
            f"   Employer: {employer}"
        )
    system = (
        "You edit one cover-letter sentence at a time. Keep the candidate's own "
        "project separate from every employer. Never add facts or employers."
    )
    user = (
        "COVER LETTER (context only):\n"
        f"{content}\n\n"
        "MISATTRIBUTED SENTENCES:\n"
        + "\n".join(lines)
        + "\n\nRewrite each numbered sentence so the named project appears as "
        "the candidate's own personal or academic work. Do not name the employer "
        "in the rewritten sentence. Keep the sentence present.\n"
        f"Answer with exactly {len(findings)} lines in the form '1. new sentence'. "
        "Write nothing else."
    )
    return [
        Message(role=MessageType.SYSTEM, content=system),
        Message(role=MessageType.USER, content=user),
    ]


def _parse_answer(text: str, count: int) -> Optional[List[str]]:
    """
    Parse exactly one numbered replacement per finding.

    Args:
        text: Raw model answer.
        count: Number of expected numbered replacements.

    Returns:
        The replacements in input order, or None for a wrong answer format.
    """
    found: Dict[int, str] = {}
    for line in (text or "").splitlines():
        match = ANSWER_LINE.match(line)
        if not match:
            continue
        number = int(match[1])
        if number in found:
            return None
        found[number] = match[2].strip().strip('"').strip()
    if sorted(found) != list(range(1, count + 1)):
        return None
    return [found[index] for index in range(1, count + 1)]


def _replace_once(content: str, old: str, new: str) -> str:
    """Replace the first whitespace-tolerant occurrence of a sentence."""
    pattern = r"\s+".join(re.escape(word) for word in old.split())
    updated, count = re.subn(pattern, lambda _match: new, content, count=1)
    return updated if count else content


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
    Rewrite only misattributed sentences and keep a replacement only when the
    whole letter passes the same misattribution and hard-fail checks.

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
    unique_findings: List[Dict[str, Any]] = []
    seen: set[str] = set()
    for finding in findings:
        sentence = str(finding.get("sentence") or "").strip()
        if sentence and sentence not in seen:
            seen.add(sentence)
            unique_findings.append(finding)
    if not unique_findings:
        return MisattributionRepairResult(content, False, 0, 0, 0.0)

    try:
        response = router.generate(
            messages=_build_messages(content, unique_findings),
            task_type=TaskType.COVER_LETTER_WRITING,
            model=model,
            temperature=REPAIR_TEMPERATURE,
            max_tokens=REPAIR_MAX_TOKENS,
            think=False,
        )
        answers = _parse_answer(getattr(response, "content", ""), len(unique_findings))
    except Exception:
        answers = None
    if answers is None:
        ms = round((time.perf_counter() - started) * 1000, 1)
        return MisattributionRepairResult(content, True, len(unique_findings), 0, ms)

    candidate = content
    fixed = 0
    for finding, replacement in zip(unique_findings, answers):
        old = str(finding.get("sentence") or "").strip()
        replacement = replacement.strip()
        if not replacement:
            continue
        trial = _replace_once(candidate, old, replacement)

        project = str(finding.get("project") or "").strip()
        employer = str(finding.get("employer") or "").strip()
        trial_findings = flag_project_employer_misattribution(trial, profile, job)
        old_sentence_still_flagged = any(
            item.get("sentence") == old
            or (
                item.get("sentence") == replacement
                and item.get("project") == project
                and item.get("employer") == employer
            )
            for item in trial_findings
        )
        if old_sentence_still_flagged:
            continue

        from .cover_letter_writer import GeneratedCoverLetter
        from .selector import SelectionOutput

        if selection is None:
            selection = SelectionOutput(
                selected_projects=[
                    {"name": str(project.name), "reason": "Personal project"}
                    for project in getattr(profile, "projects", []) or []
                ],
                keywords_to_emphasize=[],
                key_achievements=[],
                summary_suggestion="",
                raw_response="",
            )
        trial_letter = GeneratedCoverLetter(
            content=trial,
            highlighted_experiences=[],
            word_count=len(trial.split()),
            model_used="repair-check",
        )
        trial_validation = CoverLetterValidator(
            llm_router=None, strict_mode=False
        ).validate(
            trial_letter,
            job,
            profile,
            selection,
        )
        before_hard = set(before_issues or [])
        if not before_hard:
            original_letter = GeneratedCoverLetter(
                content=content,
                highlighted_experiences=[],
                word_count=len(content.split()),
                model_used="repair-before-check",
            )
            original_validation = CoverLetterValidator(
                llm_router=None,
                strict_mode=False,
            ).validate(original_letter, job, profile, selection)
            before_hard = {
                issue
                for issue in original_validation.issues
                if issue in HARD_FAIL_ISSUES
            }
        trial_hard = {
            issue for issue in trial_validation.issues if issue in HARD_FAIL_ISSUES
        }
        if trial_hard - before_hard:
            continue

        candidate = trial
        fixed += 1

    ms = round((time.perf_counter() - started) * 1000, 1)
    return MisattributionRepairResult(candidate, True, len(unique_findings), fixed, ms)
