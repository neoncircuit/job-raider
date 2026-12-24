"""Tests for the opening sentence of cover letters."""

from __future__ import annotations

from datetime import datetime

import pytest

from src.generation.cover_letter_validator import (
    HARD_FAIL_ISSUES,
    CoverLetterIssue,
    CoverLetterValidationResult,
    CoverLetterValidator,
    build_grounding_rewrite_critique,
    needs_rewrite,
)
from src.generation.cover_letter_writer import (
    _COVER_LETTER_RULES,
    GeneratedCoverLetter,
    _opening_note,
)
from src.generation.letter_opening import (
    add_role_opening,
    find_abrupt_opening,
    opening_sentence,
    role_opening,
)
from src.generation.selector import SelectionOutput
from src.models.job_listing import JobListing, JobSource
from src.models.user_profile import ContactInfo, UserProfile, WorkExperience

BODY = (
    "I built three internal services with Python at Acme Securities. "
    "I cut a reporting query from 12 seconds to 4 seconds."
)

GOOD_OPENING = (
    "The Backend Engineer role at Northwind Labs fits the Python services "
    "I built at Acme Securities."
)
TITLE = "Backend Engineer"
COMPANY = "Northwind Labs"
APP_OPENING = "I am applying for the Backend Engineer role at Northwind Labs."


def validate(opening: str) -> CoverLetterValidationResult:
    """
    Validate a made-up letter without an LLM.

    Args:
        opening: The first sentence of the letter body.

    Returns:
        The validation result.
    """
    text = (
        f"Dear Hiring Manager,\n\n{opening}\n\n{BODY}\n\n"
        "I would welcome a conversation about the role.\n\n"
        "Sincerely,\nAlex Example"
    )
    profile = UserProfile(
        name="Alex Example",
        contact=ContactInfo(email="alex@example.com", location="Singapore"),
        experience=[
            WorkExperience(
                title="Backend Engineer",
                company="Acme Securities",
                start_date=datetime(2021, 1, 1),
                end_date=datetime(2024, 1, 1),
                highlights=["Built three internal services with Python"],
            )
        ],
    )
    job = JobListing(
        title="Backend Engineer",
        company="Northwind Labs",
        job_id="opening-test",
        source=JobSource.MANUAL,
        description="Build Python services.",
    )
    selection = SelectionOutput(
        selected_projects=[],
        keywords_to_emphasize=["Python"],
        key_achievements=[],
        summary_suggestion="",
        raw_response="",
    )
    cover = GeneratedCoverLetter(
        content=text,
        highlighted_experiences=[],
        word_count=len(text.split()),
        model_used="test",
    )
    return CoverLetterValidator(llm_router=None, strict_mode=False).validate(
        cover, job, profile, selection
    )


@pytest.mark.parametrize(
    "opening",
    [
        "At Acme Securities, I built three internal services with Python.",
        "At Company C, I built three internal services with Python.",
        "At the National Library, I built three internal services.",
        "at Acme Securities I built three internal services.",
        "Dear Hiring Manager,\n\nAt Acme Securities, I built three services.",
        "Dear Ms. Tan:\nAt Acme Securities, I built three services.",
        "At eBay, I built three internal services.",
    ],
)
def test_opening_with_at_a_company_is_abrupt(opening: str) -> None:
    """A letter that starts with "At <company>" is flagged."""
    assert find_abrupt_opening(f"{opening}\n\n{BODY}", ["eBay"]) is not None


@pytest.mark.parametrize(
    "opening",
    [
        GOOD_OPENING,
        "Dear Hiring Manager,\n\n" + GOOD_OPENING,
        "At least three of my projects use Python.",
        "Attention to detail shaped my work.",
        "",
    ],
)
def test_other_openings_are_not_abrupt(opening: str) -> None:
    """Openings that do not start with "At <company>" are not flagged."""
    assert find_abrupt_opening(f"{opening}\n\n{BODY}", ["eBay"]) is None


def test_at_a_company_later_in_the_letter_is_allowed() -> None:
    """Only the first sentence is checked."""
    text = f"{GOOD_OPENING}\n\nAt Acme Securities, I cut a query time."

    assert find_abrupt_opening(text, []) is None


def test_opening_sentence_skips_the_greeting() -> None:
    """The greeting line is not the opening sentence."""
    text = f"Dear Hiring Manager,\n\n{GOOD_OPENING} {BODY}"

    assert opening_sentence(text) == GOOD_OPENING


def test_validator_flags_an_abrupt_opening() -> None:
    """The validator reports the issue and the sentence."""
    result = validate("At Acme Securities, I built three internal services.")

    assert CoverLetterIssue.ABRUPT_OPENING in result.issues
    assert result.details["abrupt_opening"].startswith("At Acme Securities")


def test_validator_accepts_an_opening_that_names_the_role() -> None:
    """A role-first opening gives no issue."""
    result = validate(GOOD_OPENING)

    assert CoverLetterIssue.ABRUPT_OPENING not in result.issues
    assert result.details["abrupt_opening"] is None


def test_abrupt_opening_triggers_a_rewrite_but_does_not_reject() -> None:
    """The claims are true, so the letter is rewritten but not rejected."""
    assert CoverLetterIssue.ABRUPT_OPENING not in HARD_FAIL_ISSUES
    assert needs_rewrite([CoverLetterIssue.ABRUPT_OPENING]) is True
    assert needs_rewrite([CoverLetterIssue.FABRICATED_TECHNOLOGY]) is True
    assert needs_rewrite([CoverLetterIssue.NO_CALL_TO_ACTION]) is False


def _result(issues: list, details: dict) -> CoverLetterValidationResult:
    """
    Build a validation result for the critique tests.

    Args:
        issues: The issues found.
        details: The validation details.

    Returns:
        A result with fixed scores.
    """
    return CoverLetterValidationResult(
        is_valid=True,
        score=85,
        issues=issues,
        word_count=220,
        structure_score=85,
        content_score=85,
        tone_score=80,
        recommendation="approve",
        details=details,
    )


def test_critique_for_the_opening_only_does_not_ask_to_delete_claims() -> None:
    """With only an abrupt opening, the facts must stay."""
    critique = build_grounding_rewrite_critique(
        _result(
            [CoverLetterIssue.ABRUPT_OPENING],
            {"abrupt_opening": "At Acme Securities, I built three services."},
        )
    )

    assert "At Acme Securities, I built three services." in critique
    assert "first sentence" in critique
    assert "unsupported claims" not in critique


def test_critique_keeps_the_claim_rules_when_both_problems_exist() -> None:
    """A false claim and an abrupt opening are both in the critique."""
    critique = build_grounding_rewrite_critique(
        _result(
            [CoverLetterIssue.ABRUPT_OPENING, CoverLetterIssue.FABRICATED_TECHNOLOGY],
            {
                "abrupt_opening": "At Acme Securities, I built three services.",
                "fabricated_technologies": ["Rust"],
            },
        )
    )

    assert "Remove these technologies: Rust" in critique
    assert "first sentence" in critique


def test_modern_rules_leave_the_first_sentence_to_the_app() -> None:
    """The modern prompt asks for a CV fact, not for a role line."""
    assert "The app writes the first sentence" in _COVER_LETTER_RULES


def test_opening_note_still_asks_for_a_complete_letter() -> None:
    """The note gives the first sentence and the full length and closing.

    Without them, the model wrote one paragraph after the first sentence.
    """
    job = JobListing(
        title=TITLE,
        company=COMPANY,
        job_id="note-test",
        source=JobSource.MANUAL,
        description="Build Python services.",
    )

    note = _opening_note(job, "modern")

    assert APP_OPENING in note
    assert "200 to 280 words" in note
    assert "asks for a conversation" in note
    assert _opening_note(job, "classic") == ""


@pytest.mark.parametrize(
    ("title", "company", "expected"),
    [
        (TITLE, COMPANY, APP_OPENING),
        (
            "Data Engineer (12-month contract)",
            "Foo Pte. Ltd.",
            "I am applying for the Data Engineer role at Foo Pte. Ltd.",
        ),
        ("", COMPANY, ""),
        (TITLE, "", ""),
        (TITLE, "Unknown", ""),
    ],
)
def test_role_opening(title: str, company: str, expected: str) -> None:
    """The sentence names the role and the company, or is empty."""
    assert role_opening(title, company) == expected


@pytest.mark.parametrize(
    "start",
    [
        "",
        "Backend Engineer at Northwind Labs\n\n",
        "Title: Backend Engineer\nCompany: Northwind Labs\n\n",
        "Applying for the Backend Engineer position at Northwind Labs. ",
        "I am excited to join Northwind Labs. ",
        "At Northwind Labs, the commitment to quality resonates with me. ",
        "Northwind Labs is seeking a Backend Engineer.\n\n",
        "Backend Engineer at Northwind Labs requires rigor. ",
        "For the role of Backend Engineer at Northwind Labs, I fit. ",
        APP_OPENING + " ",
    ],
)
def test_app_opening_replaces_the_opening_of_the_model(start: str) -> None:
    """Headings, praise, and repeated role lines do not stay in the letter."""
    text = f"{start}{BODY}\n\nI would welcome a conversation."

    result = add_role_opening(text, TITLE, COMPANY)

    assert result == f"{APP_OPENING} {BODY}\n\nI would welcome a conversation."


def test_app_opening_keeps_the_greeting_first() -> None:
    """A greeting stays before the app's sentence."""
    result = add_role_opening(f"Dear Hiring Manager,\n\n{BODY}", TITLE, COMPANY)

    assert result == f"Dear Hiring Manager,\n\n{APP_OPENING} {BODY}"


def test_company_suffix_does_not_break_a_sentence() -> None:
    """The full stops in "Pte. Ltd." do not leave a piece of a sentence."""
    text = f"At Foo Pte. Ltd., the mission inspires me. {BODY}"

    result = add_role_opening(text, TITLE, "Foo Pte. Ltd.")

    assert result == f"{role_opening(TITLE, 'Foo Pte. Ltd.')} {BODY}"


def test_fact_about_a_past_job_at_the_same_company_stays() -> None:
    """A CV fact from the target company is not dropped."""
    text = "At Northwind Labs, I cut a query to 4 seconds."

    result = add_role_opening(text, TITLE, COMPANY, employers=[COMPANY])

    assert result == f"{APP_OPENING} {text}"


@pytest.mark.parametrize(
    "text", ["I am excited to join Northwind Labs.", "Backend Engineer", ""]
)
def test_text_stays_when_nothing_else_would_be_left(text: str) -> None:
    """The letter never becomes only the app's sentence."""
    assert add_role_opening(text, TITLE, COMPANY) == text
