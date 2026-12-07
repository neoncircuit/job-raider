"""Tests for first-person voice and section-label cleanup in cover letters."""

from __future__ import annotations

from datetime import datetime

import pytest

from src.generation.cover_letter_validator import (
    HARD_FAIL_ISSUES,
    CoverLetterIssue,
    CoverLetterValidationResult,
    CoverLetterValidator,
    build_grounding_rewrite_critique,
)
from src.generation.cover_letter_writer import (
    _CLASSIC_COVER_LETTER_RULES,
    _COVER_LETTER_RULES,
    GeneratedCoverLetter,
)
from src.generation.letter_voice import (
    flag_third_person_sentences,
    remove_section_labels,
)
from src.generation.selector import SelectionOutput
from src.models.job_listing import JobListing, JobSource
from src.models.user_profile import ContactInfo, UserProfile, WorkExperience

BODY = (
    "I built three internal services with Python at Acme Securities. "
    "I cut a reporting query from 12 seconds to 4 seconds."
)


def make_profile() -> UserProfile:
    """
    Create a synthetic profile with a made-up name and employer.

    Returns:
        A profile for Alex Example at Acme Securities.
    """
    return UserProfile(
        name="Alex Example",
        contact=ContactInfo(email="alex@example.com", location="Singapore"),
        experience=[
            WorkExperience(
                title="Backend Engineer",
                company="Acme Securities",
                start_date=datetime(2021, 1, 1),
                end_date=datetime(2024, 1, 1),
                highlights=[
                    "Built three internal services with Python",
                    "Cut a reporting query from 12 seconds to 4 seconds",
                ],
            )
        ],
    )


def make_job() -> JobListing:
    """
    Create a synthetic target job.

    Returns:
        A job listing at Beacon Works.
    """
    return JobListing(
        title="Backend Engineer",
        company="Beacon Works",
        job_id="voice-test",
        source=JobSource.MANUAL,
        description="Build Python services.",
    )


def make_selection() -> SelectionOutput:
    """
    Create an empty synthetic selection result.

    Returns:
        A selection with no projects.
    """
    return SelectionOutput(
        selected_projects=[],
        keywords_to_emphasize=["Python"],
        key_achievements=[],
        summary_suggestion="",
        raw_response="",
    )


def letter(body: str) -> str:
    """
    Wrap a body in a greeting, a role line, a closing and a sign-off.

    Args:
        body: The evidence paragraph.

    Returns:
        A full letter text.
    """
    return (
        "Dear Hiring Manager,\n\n"
        "I am applying for the Backend Engineer role at Beacon Works.\n\n"
        f"{body}\n\n"
        "I would welcome a conversation about the role.\n\n"
        "Sincerely,\nAlex Example"
    )


def validate(text: str) -> CoverLetterValidationResult:
    """
    Validate a letter text without an LLM.

    Args:
        text: Letter text.

    Returns:
        The validation result.
    """
    cover = GeneratedCoverLetter(
        content=text,
        highlighted_experiences=[],
        word_count=len(text.split()),
        model_used="test",
    )
    return CoverLetterValidator(llm_router=None, strict_mode=False).validate(
        cover, make_job(), make_profile(), make_selection()
    )


@pytest.mark.parametrize(
    "label",
    [
        "**Concrete Hook:**",
        "**Experience Paragraph 1:**",
        "# Hook",
        "Call to Action:",
    ],
)
def test_label_lines_are_removed(label: str) -> None:
    """A line that is only a section label is removed."""
    text = f"Dear Hiring Manager,\n\n{label}\n{BODY}\n\nSincerely,\nAlex Example"

    cleaned = remove_section_labels(text)

    assert label not in cleaned
    assert BODY in cleaned


def test_bold_markers_in_a_sentence_are_removed() -> None:
    """Bold markers around words in a sentence are removed, the words stay."""
    cleaned = remove_section_labels("I built **three** services with **Python**.")

    assert cleaned == "I built three services with Python."


def test_greeting_sign_off_and_colon_sentence_stay() -> None:
    """The greeting, the sign-off, the name and a colon sentence are kept."""
    text = (
        "Dear Hiring Manager,\n\n"
        "I used three tools: Python, Docker and FastAPI.\n\n"
        "Sincerely,\nAlex Example"
    )

    assert remove_section_labels(text) == text


def test_removed_label_leaves_no_empty_paragraph() -> None:
    """A label on its own paragraph does not leave three line breaks."""
    text = f"Dear Hiring Manager,\n\n**Concrete Hook:**\n\n{BODY}"

    cleaned = remove_section_labels(text)

    assert "\n\n\n" not in cleaned
    assert cleaned == f"Dear Hiring Manager,\n\n{BODY}"


@pytest.mark.parametrize(
    "sentence",
    [
        "Alex Example has built three internal services with Python.",
        "Alex built three internal services with Python.",
        "The candidate built three internal services with Python.",
    ],
)
def test_third_person_body_gives_the_issue(sentence: str) -> None:
    """A body that names the candidate gives THIRD_PERSON_VOICE."""
    result = validate(letter(sentence))

    assert CoverLetterIssue.THIRD_PERSON_VOICE in result.issues
    assert sentence in result.details["third_person_sentences"]


def test_my_name_is_and_sign_off_do_not_give_the_issue() -> None:
    """'My name is <name>' and the name in the sign-off are first person."""
    result = validate(letter(f"My name is Alex Example. {BODY}"))

    assert CoverLetterIssue.THIRD_PERSON_VOICE not in result.issues
    assert result.details["third_person_sentences"] == []


CLOSING_NO_SIGN_OFF = (
    "Dear Hiring Manager,\n\n"
    "I built three internal services with Python.\n\n"
    "Thank you for considering my application."
)


@pytest.mark.parametrize(
    "signature",
    [
        "\n\nAlex Example\nalex.example@example.com",
        "\nAlex Example\nEmail: alex.example@example.com",
        "\n\nAlex Example",
    ],
)
def test_name_and_contact_lines_without_sign_off_are_not_flagged(
    signature: str,
) -> None:
    """A closing name line and contact lines are not body sentences."""
    text = CLOSING_NO_SIGN_OFF + signature

    assert flag_third_person_sentences(text, "Alex Example") == []


@pytest.mark.parametrize(
    "sentence",
    [
        "I am Alex Example with a background in data.",
        "I'm Alex Example.",
    ],
)
def test_i_am_name_is_first_person(sentence: str) -> None:
    """'I am <name>' introduces the writer in the first person."""
    text = f"Dear Hiring Manager,\n\n{sentence} {BODY}\n\nSincerely,\nAlex Example"

    assert flag_third_person_sentences(text, "Alex Example") == []


def test_third_person_body_before_name_closing_is_still_flagged() -> None:
    """A third-person sentence before a closing name line is still found."""
    text = (
        "Dear Hiring Manager,\n\n"
        "Alex looks forward to the interview.\n\n"
        "Alex Example\nalex.example@example.com"
    )

    found = flag_third_person_sentences(text, "Alex Example")

    assert len(found) == 1
    assert "Alex looks forward to the interview." in found[0]


def test_third_person_voice_is_a_hard_fail() -> None:
    """THIRD_PERSON_VOICE triggers the grounding rewrite."""
    assert CoverLetterIssue.THIRD_PERSON_VOICE in HARD_FAIL_ISSUES


def test_critique_asks_for_the_first_person() -> None:
    """The critique tells the rewrite to use the first person."""
    result = validate(letter("Alex built three internal services with Python."))

    critique = build_grounding_rewrite_critique(result)

    assert "first person" in critique
    assert "Alex" in critique


def test_writer_rules_ask_for_first_person_and_no_labels() -> None:
    """Both writer rule sets ask for the first person and forbid labels."""
    for rules in (_COVER_LETTER_RULES, _CLASSIC_COVER_LETTER_RULES):
        assert "first person" in rules
        assert "section labels" in rules
