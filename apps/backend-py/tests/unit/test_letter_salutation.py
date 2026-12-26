"""Unit tests for the greeting and the sign-off of a modern letter."""

import pytest

from src.generation.cover_letter_formatter import (
    pdf_paragraph_text,
    recipient_name,
)
from src.generation.cover_letter_grounding import _strip_leading_greeting
from src.generation.letter_salutation import add_salutation, letter_greeting

BODY = "I am applying for the Engineer role at Acme.\n\nI built an API."


@pytest.mark.parametrize(
    ("company", "expected"),
    [
        ("Acme", "Dear Acme Hiring Team,"),
        ("ACME PTE. LTD.", "Dear ACME Hiring Team,"),
        ("National Lab (NL)", "Dear National Lab Hiring Team,"),
        ("Unknown", "Dear Hiring Team,"),
        ("", "Dear Hiring Team,"),
    ],
)
def test_greeting_names_the_company(company, expected):
    """The greeting uses the plain company name, or no name when unknown."""
    assert letter_greeting(company) == expected


def test_letter_gets_a_greeting_and_a_sign_off():
    """The body stays the same between the two new parts."""
    result = add_salutation(BODY, "Acme", "Jane Doe")

    assert result == f"Dear Acme Hiring Team,\n\n{BODY}\n\nYours sincerely,\nJane Doe"


def test_adding_twice_changes_nothing():
    """A letter that has both parts does not get them again."""
    once = add_salutation(BODY, "Acme", "Jane Doe")

    assert add_salutation(once, "Acme", "Jane Doe") == once


def test_parts_from_the_model_are_replaced_and_links_stay():
    """The model's own greeting and sign-off go; a link under them stays."""
    text = (
        f"Dear Hiring Manager,\n\n{BODY}\n\nBest regards,\nJane Doe\n"
        "https://example.com/jane"
    )

    result = add_salutation(text, "Acme", "Jane Doe")

    assert "Hiring Manager" not in result
    assert "Best regards" not in result
    assert result.count("Jane Doe") == 1
    assert "https://example.com/jane" in result
    assert result.endswith("Yours sincerely,\nJane Doe")


def test_long_company_greeting_is_not_read_as_a_claim():
    """A second proofread must not join the greeting to the first sentence."""
    greeting = letter_greeting("Centre for Strategic Studies and Technologies")

    assert _strip_leading_greeting(f"{greeting} I built an API.") == "I built an API."


def test_pdf_keeps_the_name_on_its_own_line():
    """The PDF library joins lines unless a line break is given."""
    assert pdf_paragraph_text("Yours sincerely,\nJane") == "Yours sincerely,<br/>Jane"


def test_export_recipient_agrees_with_the_greeting():
    """A letter to the hiring team is not addressed to a hiring manager."""
    letter = add_salutation(BODY, "Acme", "Jane Doe")

    assert recipient_name(letter) == "Hiring Team"
    assert recipient_name("Dear Hiring Manager,\n\nHello.") == "Hiring Manager"
