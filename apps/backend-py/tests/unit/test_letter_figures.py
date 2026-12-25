"""Tests for the removal of figures that are not on the CV."""

from __future__ import annotations

from datetime import datetime

import pytest

from src.generation.letter_figures import CLOSING_SENTENCE, remove_unsupported_figures
from src.models.user_profile import ContactInfo, Project, UserProfile, WorkExperience

COMPANY = "Foo Pte. Ltd."
OPENING = "I am applying for the Tier 2 Engineer role at Foo Pte. Ltd."
FACT = "I built Python services for transaction review at Acme Securities."
CLOSING = "I would like to discuss the role."


def make_profile() -> UserProfile:
    """
    Create a synthetic profile with some figures.

    Returns:
        A profile with one employer and one project.
    """
    return UserProfile(
        name="Alex Example",
        contact=ContactInfo(
            email="alex@example.com", phone="+65 5550 1234", location="Singapore"
        ),
        experience=[
            WorkExperience(
                title="Engineer",
                company="Acme Securities",
                start_date=datetime(2020, 1, 1),
                end_date=datetime(2024, 1, 1),
                highlights=[
                    "Cut a query from 12 seconds to 4 seconds",
                    "Raised precision from 70 to 82%",
                    "Processed 10,000 records with a team of 3",
                    "Cut the release time from weeks to days",
                ],
            )
        ],
        projects=[
            Project(
                name="Ledger Bridge",
                description="Validates records",
                highlights=["Made imports 5x faster"],
            )
        ],
    )


def clean(sentence: str, closing: str = CLOSING, job_text: str = "") -> str:
    """
    Run the step on a letter with one extra sentence.

    Args:
        sentence: The sentence after the fact.
        closing: The last paragraph.
        job_text: The job post.

    Returns:
        The letter after the step.
    """
    text = f"{OPENING} {FACT} {sentence}\n\n{closing}"
    return remove_unsupported_figures(text, make_profile(), COMPANY, OPENING, job_text)


@pytest.mark.parametrize(
    "sentence",
    [
        "I cut a query from 12 seconds to 4 seconds.",
        "I raised precision from 70% to 82%.",
        "I raised precision to 82 percent.",
        "I processed 10k records with a team of three.",
        "I made imports 5 times faster.",
        "I cut the release time from weeks to days.",
        "I joined Acme Securities in 2020.",
        "I have 4 years of experience.",
        "I used GPT-4 and S3 in two projects.",
        "Call me at +65 5550 1234.",
        "Please see https://example.com/2026/7 for more.",
    ],
)
def test_supported_figures_stay(sentence: str) -> None:
    """Figures from the CV stay in all their usual forms."""
    assert clean(sentence) == f"{OPENING} {FACT} {sentence}\n\n{CLOSING}"


@pytest.mark.parametrize(
    "sentence",
    [
        "I validated over 10 million records per week.",
        "I reduced error rates from 15% to 7%.",
        "I reduced manual work by thirty percent.",
        "I cut costs by 12%.",
        "I cut the setup from months to hours.",
        "I doubled the revenue.",
    ],
)
def test_sentence_with_an_invented_figure_is_removed(sentence: str) -> None:
    """A number that the CV does not have takes its sentence with it."""
    assert clean(sentence) == f"{OPENING} {FACT}\n\n{CLOSING}"


@pytest.mark.parametrize(
    "tail", ["which reduced review time by 30%", "reducing errors by 15%"]
)
def test_only_the_clause_with_the_invented_figure_is_removed(tail: str) -> None:
    """The fact before the clause stays."""
    result = clean(f"I also added schema validation to each import, {tail}.")

    assert result == (
        f"{OPENING} {FACT} I also added schema validation to each import.\n\n{CLOSING}"
    )


def test_figure_from_the_job_post_is_not_a_candidate_fact() -> None:
    """The job post supports a sentence about the company, not about "I"."""
    post = "We serve 500 clinics."

    assert "500" in clean("The team serves 500 clinics.", job_text=post)
    assert "500" not in clean("I served 500 clinics.", job_text=post)


def test_closing_with_an_invented_figure_is_replaced() -> None:
    """The letter still ends with a request for a conversation."""
    result = clean("I like tests.", closing="Let me add 40% to your sales.")

    assert result == f"{OPENING} {FACT} I like tests.\n\n{CLOSING_SENTENCE}"
