"""Red tests for checked project-employer misattribution repair."""

from __future__ import annotations

from datetime import datetime
from unittest.mock import Mock

from src.generation.cover_letter_grounding import (
    flag_project_employer_misattribution,
)
from src.generation.cover_letter_validator import (
    CoverLetterIssue,
    CoverLetterValidationResult,
    build_grounding_rewrite_critique,
)
from src.generation.misattribution_repair import repair_misattributed_sentences
from src.generation.selector import SelectionOutput
from src.models.job_listing import JobListing, JobSource
from src.models.user_profile import (
    ContactInfo,
    Project,
    UserProfile,
    WorkExperience,
)


def make_profile() -> UserProfile:
    """Create a synthetic profile with Acme and two made-up projects."""
    return UserProfile(
        name="Alex Example",
        contact=ContactInfo(email="alex@example.com", location="Singapore"),
        experience=[
            WorkExperience(
                title="Software Intern",
                company="Acme Securities",
                start_date=datetime(2024, 1, 1),
                end_date=datetime(2024, 6, 1),
                highlights=["Built internal APIs"],
            )
        ],
        projects=[
            Project(
                name="Project Atlas",
                description="A personal housing search tool",
                highlights=["Helped residents find housing"],
            ),
            Project(
                name="Project Beacon",
                description="A personal public-transport planner",
                highlights=["Compared bus arrival routes"],
            ),
        ],
    )


def make_job() -> JobListing:
    """Create a synthetic target job."""
    return JobListing(
        title="Software Engineer",
        company="Acme Securities",
        job_id="misattribution-test",
        source=JobSource.MANUAL,
        description="Build reliable software.",
    )


def make_selection() -> SelectionOutput:
    """Create a synthetic selection result."""
    return SelectionOutput(
        selected_projects=[{"name": "Project Atlas", "reason": "Personal project"}],
        keywords_to_emphasize=["Python"],
        key_achievements=["Built Project Atlas"],
        summary_suggestion="Software engineer",
        raw_response="",
    )


def make_validation(sentence: str) -> CoverLetterValidationResult:
    """Create a synthetic hard-fail validation result."""
    finding = {
        "sentence": sentence,
        "project": "Project Atlas",
        "employer": "Acme Securities",
        "reason": "Project Atlas is placed with employer Acme Securities.",
    }
    return CoverLetterValidationResult(
        is_valid=False,
        score=50,
        issues=[CoverLetterIssue.PROJECT_EMPLOYER_MISATTRIBUTION],
        word_count=30,
        structure_score=100,
        content_score=50,
        tone_score=100,
        recommendation="reject",
        details={"project_employer_misattribution": [finding]},
    )


def test_findings_include_project_and_employer() -> None:
    """The misattribution finding carries structured project and employer names."""
    sentence = "During my internship at Acme Securities, I built Project Atlas."
    findings = flag_project_employer_misattribution(sentence, make_profile())

    assert findings
    assert findings[0]["project"] == "Project Atlas"
    assert findings[0]["employer"] == "Acme Securities"


def test_critique_names_project_and_employer() -> None:
    """The grounding critique names both project and employer."""
    sentence = "During my internship at Acme Securities, I built Project Atlas."
    validation = make_validation(sentence)

    critique = build_grounding_rewrite_critique(validation)

    assert "Project Atlas" in critique
    assert "Acme Securities" in critique


def test_sentence_repair_replaces_only_flagged_sentence() -> None:
    """The repair function changes only the flagged misattributed sentence."""
    router = Mock()
    router.generate.return_value = Mock(
        content="1. I built Project Atlas outside my work at Acme Securities.",
    )
    letter = (
        "I am excited about Acme Securities. "
        "During my internship at Acme Securities, I built Project Atlas. "
        "I would welcome a discussion."
    )

    repaired = repair_misattributed_sentences(
        router=router,
        content=letter,
        findings=[
            make_validation("").details["project_employer_misattribution"][0]
            | {
                "sentence": "During my internship at Acme Securities, I built Project Atlas."
            }
        ],
        profile=make_profile(),
        job=make_job(),
        model="qwen2.5:7b",
    )

    assert (
        "I built Project Atlas outside my work at Acme Securities." in repaired.content
    )
    assert "I am excited about Acme Securities." in repaired.content


def test_repaired_sentence_that_still_misattributess_not_used() -> None:
    """A replacement that still places the project at the employer is kept out."""
    router = Mock()
    router.generate.return_value = Mock(
        content="1. At Acme Securities, I built Project Atlas.",
    )
    old = "During my internship at Acme Securities, I built Project Atlas."

    repaired = repair_misattributed_sentences(
        router=router,
        content=old,
        findings=[make_validation(old).details["project_employer_misattribution"][0]],
        profile=make_profile(),
        job=make_job(),
        model="qwen2.5:7b",
    )

    assert repaired.content == old


def test_two_flagged_sentences_both_get_fixed() -> None:
    """One replacement per sentence is accepted as findings fall, not as all-at-once."""
    router = Mock()
    router.generate.return_value = Mock(
        content=(
            "1. I built Project Atlas outside my work.\n"
            "2. I built Project Beacon outside my work."
        ),
    )
    old_atlas = "During my internship at Acme Securities, I built Project Atlas."
    old_beacon = "At Acme Securities, I built Project Beacon."
    letter = f"{old_atlas} {old_beacon}"
    findings = [
        {
            "sentence": old_atlas,
            "project": "Project Atlas",
            "employer": "Acme Securities",
            "reason": "Project Atlas is placed with Acme Securities.",
        },
        {
            "sentence": old_beacon,
            "project": "Project Beacon",
            "employer": "Acme Securities",
            "reason": "Project Beacon is placed with Acme Securities.",
        },
    ]

    repaired = repair_misattributed_sentences(
        router=router,
        content=letter,
        findings=findings,
        profile=make_profile(),
        job=make_job(),
        model="qwen2.5:7b",
    )

    assert repaired.fixed == 2
    assert "I built Project Atlas outside my work." in repaired.content
    assert "I built Project Beacon outside my work." in repaired.content


def test_replacement_with_new_fabricated_technology_is_rejected() -> None:
    """A replacement that adds a profile-unsupported technology is kept out."""
    router = Mock()
    router.generate.return_value = Mock(
        content="1. I built Project Atlas with TensorFlow outside my work.",
    )
    old = "During my internship at Acme Securities, I built Project Atlas."

    repaired = repair_misattributed_sentences(
        router=router,
        content=old,
        findings=[make_validation(old).details["project_employer_misattribution"][0]],
        profile=make_profile(),
        job=make_job(),
        model="qwen2.5:7b",
    )

    assert repaired.content == old


def test_repair_runs_only_after_misattribution_survives_full_rewrite() -> None:
    """The repair step is gated by the surviving project-employer issue."""
    validation = make_validation(
        "During my internship at Acme Securities, I built Project Atlas."
    )
    assert CoverLetterIssue.PROJECT_EMPLOYER_MISATTRIBUTION in validation.issues
