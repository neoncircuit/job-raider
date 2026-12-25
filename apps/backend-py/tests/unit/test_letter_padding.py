"""Tests for the removal of padding sentences from cover letters."""

from __future__ import annotations

from datetime import datetime

import pytest

from src.generation.letter_padding import MIN_LETTER_WORDS, remove_padding
from src.models.user_profile import ContactInfo, Project, UserProfile, WorkExperience

COMPANY = "Foo Pte. Ltd."
OPENING = "I am applying for the Backend Engineer role at Foo Pte. Ltd."
WORK = (
    "At Acme Securities, I built Python services for transaction review and "
    "cut a PostgreSQL reporting query from 12 seconds to 4 seconds."
)
PROJECT = (
    "In my Ledger Bridge project, I reduced import errors by 30% with schema "
    "validation of every ledger record."
)
CLOSING = "I would welcome a conversation about the role."
PADDING = "This experience aligns closely with the needs of your team."
# Neutral CV facts that keep a test letter above the shortest length.
LONG = (
    "I also maintained Docker development environments, wrote runbooks for "
    "incident response, measured latency on dashboards, trained interns on "
    "release checklists, migrated nightly batch exports, documented audit "
    "trails, tuned caching for quarterly statements, scheduled backups, "
    "reviewed vendor contracts, monitored queue depth, archived invoices, "
    "translated customer complaints into tickets, hosted weekly demos, "
    "benchmarked compression formats, encrypted payroll files, sampled "
    "sensor readings, compared courier routes, and catalogued warehouse stock."
)


def make_profile() -> UserProfile:
    """
    Create a synthetic profile that supports the test letter.

    Returns:
        A profile with one employer and one project.
    """
    return UserProfile(
        name="Alex Example",
        contact=ContactInfo(email="alex@example.com", location="Singapore"),
        experience=[
            WorkExperience(
                title="Backend Engineer",
                company="Acme Securities",
                start_date=datetime(2020, 1, 1),
                end_date=datetime(2024, 1, 1),
                highlights=[
                    "Built Python services for transaction review",
                    "Cut a PostgreSQL reporting query from 12 seconds to 4 seconds",
                    LONG,
                ],
            )
        ],
        projects=[
            Project(
                name="Ledger Bridge",
                description="Validates ledger records",
                highlights=["Reduced import errors by 30% with schema validation"],
            )
        ],
    )


def letter(work: str = WORK, project: str = PROJECT, closing: str = CLOSING) -> str:
    """
    Build a letter that is long enough for sentences to be removed.

    Args:
        work: The work paragraph.
        project: The project paragraph.
        closing: The closing paragraph.

    Returns:
        The letter text.
    """
    return "\n\n".join([f"{OPENING} {work}", LONG, project, closing])


def clean(text: str, extra_facts: str = "") -> str:
    """
    Run the step for the test job.

    Args:
        text: Letter text.
        extra_facts: Other verified text.

    Returns:
        The letter after the step.
    """
    return remove_padding(text, make_profile(), COMPANY, OPENING, extra_facts)


def test_letter_with_only_facts_is_unchanged() -> None:
    """Sentences with CV facts stay, and "Pte. Ltd." does not split a name."""
    assert clean(letter()) == letter()


@pytest.mark.parametrize(
    "padding",
    [
        PADDING,
        "This work demonstrated my ability to handle Python tasks.",
        "Careful code reviews are a critical aspect of my experience.",
        WORK,
        "This matters at Foo Pte. Ltd. because quality is essential.",
    ],
)
def test_sentence_without_a_new_fact_is_removed(padding: str) -> None:
    """Links to the job, self-praise, and repeated facts are padding."""
    assert clean(letter(project=f"{PROJECT} {padding}")) == letter()


@pytest.mark.parametrize(
    "tail",
    [
        "which aligns closely with the needs of your team",
        "demonstrating my ability to deliver",
        "a skill that is essential for this role",
    ],
)
def test_trailing_clause_without_a_new_fact_is_removed(tail: str) -> None:
    """The fact stays and only the clause after it goes."""
    assert clean(letter(project=f"{PROJECT[:-1]}, {tail}.")) == letter()


def test_trailing_clause_with_a_fact_stays() -> None:
    """A clause that gives a result from the CV is not padding."""
    text = letter(
        project="In my Ledger Bridge project, I added schema validation, which "
        "reduced import errors by 30%."
    )

    assert clean(text) == text


def test_unsupported_number_stays_for_the_proofread() -> None:
    """The step does not hide a false figure; the proofread must report it."""
    text = letter(project=f"{PROJECT} This raised revenue by 75%.")

    assert "75%" in clean(text)


def test_opening_closing_and_links_stay() -> None:
    """The first sentence, the last paragraph, and links are never removed."""
    link = "Please see https://example.com/alex for more."
    text = letter(project=f"{PROJECT} {link}", closing=f"{PADDING} {CLOSING}")

    assert clean(text) == text


def test_verified_company_brief_counts_as_fact() -> None:
    """A sentence from the verified company brief is not padding."""
    sentence = "The focus on coastal flood barriers is why I want to join."
    text = letter(project=f"{PROJECT} {sentence}")

    assert clean(text, "Builds coastal flood barriers for cities.") == text
    assert clean(text) == letter()


def test_sentence_that_first_names_a_project_stays() -> None:
    """The next sentence ("This service ...") needs the name before it."""
    text = letter(
        project="My project Ledger Bridge shows my proficiency with Python. This "
        "service reduced import errors by 30% with schema validation."
    )

    assert clean(text) == text


def test_paragraph_with_only_padding_is_removed() -> None:
    """No empty paragraph is left."""
    text = letter(project=f"{PROJECT}\n\n{PADDING}")

    assert clean(text) == letter()


def test_short_letter_is_not_made_shorter() -> None:
    """The step stops before the letter is too short."""
    text = f"{OPENING} {WORK} {PADDING}\n\n{PROJECT}\n\n{CLOSING}"

    assert len(text.split()) < MIN_LETTER_WORDS
    assert clean(text) == text


def test_step_gives_the_same_result_twice() -> None:
    """The service runs the step again after a repair."""
    once = clean(letter(project=f"{PROJECT} {PADDING}"))

    assert clean(once) == once
