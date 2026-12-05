"""
Tests for proofread false alarms.

A sentence about the reader or the company is not a candidate claim.
A job title can differ by a hyphen, a bracket note, or a suffix.
A company name can differ by a hyphen.
"""

from src.generation.cover_letter_grounding import (
    flag_ungrounded_sentences,
    ungrounded_overclaim_words,
)
from src.generation.cover_letter_validator import (
    CoverLetterIssue,
    CoverLetterValidator,
)
from src.generation.cover_letter_writer import GeneratedCoverLetter
from src.generation.selector import SelectionOutput
from src.models.job_listing import JobListing, JobSource
from src.models.user_profile import (
    ContactInfo,
    Project,
    Skill,
    SkillCategory,
    UserProfile,
)


def _profile() -> UserProfile:
    """
    Build a made-up profile with no deploy, production, or deliver facts.

    Returns:
        Profile used by the false-alarm tests.
    """
    return UserProfile(
        name="Avery Example",
        contact=ContactInfo(email="avery@example.com", location="Singapore"),
        summary="Studies machine learning",
        skills=[Skill(name="Python", category=SkillCategory.PROGRAMMING_LANGUAGE)],
        projects=[
            Project(
                name="Project Atlas",
                description="Image classification experiments",
                technologies=["Python"],
                highlights=["Trained a classifier on sample images"],
            )
        ],
    )


def _selection() -> SelectionOutput:
    """
    Build a selection that names only the made-up project.

    Returns:
        Selection output for the validator.
    """
    return SelectionOutput(
        selected_projects=[
            {"name": "Project Atlas", "reason": "Image classification experiments"}
        ],
        keywords_to_emphasize=["Python"],
        key_achievements=["Trained a classifier on sample images"],
        summary_suggestion="Studies machine learning",
        raw_response="",
    )


def _validate(
    content: str,
    *,
    title: str = "Full Stack AI Engineer",
    company: str = "Acme Labs",
):
    """
    Validate one made-up letter.

    Args:
        content: Cover-letter text.
        title: Job title for the check.
        company: Company name for the check.

    Returns:
        Validator result for the letter.
    """
    letter = GeneratedCoverLetter(
        content=content,
        highlighted_experiences=[],
        word_count=len(content.split()),
        model_used="test",
    )
    job = JobListing(
        title=title,
        company=company,
        job_id="proofread-false-alarm",
        source=JobSource.MANUAL,
        description="Build software with Python.",
    )
    return CoverLetterValidator().validate(letter, job, _profile(), _selection())


def _flagged_text(result) -> str:
    """
    Join ungrounded sentences and unsupported overclaim sentences.

    Args:
        result: Validator result.

    Returns:
        Lowercase text of the flagged sentences.
    """
    parts = list(result.details["ungrounded_sentences"])
    for item in result.details["unsupported_overclaims"]:
        parts.append(item["sentence"])
    return " ".join(parts).lower()


def test_is_reader_statement_for_company_and_reader_subjects():
    """A reader or company subject with no quantity is a reader statement."""
    from src.generation.cover_letter_grounding import is_reader_statement

    you_sentence = (
        "At Acme Labs, you are pioneering tools that help analysts deliver "
        "timely insights."
    )
    assert is_reader_statement(you_sentence, "Acme Labs") is True
    assert (
        is_reader_statement(
            "At Acme Labs, analysts deliver timely insights.",
            "Acme Labs",
        )
        is True
    )
    assert (
        is_reader_statement(
            "At the Acme Labs, analysts deliver timely insights.",
            "Acme Labs",
        )
        is True
    )


def test_is_reader_statement_keeps_first_person_and_quantities():
    """First person, a number, a duration, or a percent stays in the check."""
    from src.generation.cover_letter_grounding import is_reader_statement

    assert (
        is_reader_statement("My models were deployed to production.", "Acme Labs")
        is False
    )
    assert (
        is_reader_statement("We deployed the service to production.", "Acme Labs")
        is False
    )
    assert (
        is_reader_statement("Your team reduced latency by 40%.", "Acme Labs") is False
    )
    assert (
        is_reader_statement(
            "Your team spent three years on the tools.",
            "Acme Labs",
        )
        is False
    )


def test_reader_deliver_sentence_has_no_overclaim_or_weak_overlap():
    """A reader sentence with an overclaim word is not a candidate claim."""
    sentence = (
        "At Acme Labs, you are pioneering tools that help analysts deliver "
        "timely insights."
    )
    resume = ["Trained a classifier on sample images"]
    assert ungrounded_overclaim_words(sentence, resume) == []
    assert flag_ungrounded_sentences(sentence, resume) == []

    result = _validate(sentence)
    assert CoverLetterIssue.UNSUPPORTED_OVERCLAIM not in result.issues
    assert "deliver" not in _flagged_text(result)


def test_company_subject_deliver_sentence_is_not_flagged():
    """A sentence that starts with the company is not a candidate claim."""
    sentence = "At Acme Labs, analysts deliver timely insights with new tools."
    result = _validate(sentence, company="Acme Labs")
    assert CoverLetterIssue.UNSUPPORTED_OVERCLAIM not in result.issues
    assert "deliver" not in _flagged_text(result)


def test_my_deployed_sentence_is_still_flagged():
    """A first-person deploy claim with no CV support stays flagged."""
    sentence = "My models were deployed to production."
    result = _validate(sentence)
    assert CoverLetterIssue.UNSUPPORTED_OVERCLAIM in result.issues
    assert "deployed" in _flagged_text(result)


def test_we_deployed_sentence_is_still_flagged():
    """A first-person plural deploy claim with no CV support stays flagged."""
    sentence = "We deployed the service to production."
    result = _validate(sentence)
    assert CoverLetterIssue.UNSUPPORTED_OVERCLAIM in result.issues
    assert "deployed" in _flagged_text(result)


def test_reader_sentence_with_a_percent_is_still_checked():
    """A number keeps the overlap check on a reader sentence."""
    sentence = "Your team reduced latency by 40%."
    result = _validate(sentence)
    assert "latency" in _flagged_text(result)


def test_mentions_job_title_accepts_hyphen_bracket_and_suffix():
    """The helper matches a title variant and rejects a one-word core."""
    from src.generation.cover_letter_validator import mentions_job_title

    letter = "I am a Full Stack AI Engineer at Acme Labs."
    assert mentions_job_title(letter, "Full-Stack AI Engineer") is True
    assert mentions_job_title(letter, "Full Stack AI Engineer (Workspace)") is True
    assert mentions_job_title(letter, "Full Stack AI Engineer - Analytics") is True
    assert mentions_job_title("I work as an engineer.", "Engineer (Platform)") is False


def test_title_variants_count_as_mentioned():
    """Hyphen, bracket, and suffix titles match the role in the letter."""
    letter = (
        "I am writing as a Full Stack AI Engineer at Acme Labs. "
        "My Project Atlas work used Python."
    )
    titles = (
        "Full-Stack AI Engineer",
        "Full Stack AI Engineer (Workspace)",
        "Full Stack AI Engineer - Analytics",
    )
    for title in titles:
        result = _validate(letter, title=title, company="Acme Labs")
        assert result.details["job_title_mentioned"] is True
        assert CoverLetterIssue.MISSING_JOB_TITLE not in result.issues


def test_letter_without_the_role_is_missing_job_title():
    """A letter that never names the role still misses the job title."""
    letter = (
        "I am writing to Acme Labs about Project Atlas. "
        "My work used Python on that project."
    )
    result = _validate(letter, title="Full Stack AI Engineer", company="Acme Labs")
    assert result.details["job_title_mentioned"] is False
    assert CoverLetterIssue.MISSING_JOB_TITLE in result.issues


def test_one_word_core_title_does_not_match():
    """A core title of one word does not match the word alone."""
    letter = "I work as an engineer at Acme Labs. " "My Project Atlas work used Python."
    result = _validate(letter, title="Engineer (Platform)", company="Acme Labs")
    assert result.details["job_title_mentioned"] is False
    assert CoverLetterIssue.MISSING_JOB_TITLE in result.issues


def test_mentions_company_accepts_a_hyphen():
    """The helper matches a company name that differs by a hyphen."""
    from src.generation.cover_letter_validator import mentions_company

    assert mentions_company("I am writing to Acme-Labs.", "Acme Labs") is True


def test_hyphenated_company_in_the_letter_matches():
    """Acme-Labs in a letter matches the company Acme Labs."""
    letter = (
        "I am writing to Acme-Labs as a Full Stack AI Engineer. "
        "My Project Atlas work used Python."
    )
    result = _validate(
        letter,
        title="Full Stack AI Engineer",
        company="Acme Labs",
    )
    assert result.details["company_mentioned"] is True
    assert CoverLetterIssue.MISSING_COMPANY not in result.issues
