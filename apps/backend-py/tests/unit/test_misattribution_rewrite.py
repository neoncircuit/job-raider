"""Tests for checked project-employer misattribution repair at paragraph level."""

from __future__ import annotations

from datetime import datetime
from unittest.mock import Mock

import pytest

from src.generation.cover_letter_grounding import (
    flag_project_employer_misattribution,
)
from src.generation.cover_letter_validator import (
    CoverLetterIssue,
    CoverLetterValidationResult,
    build_grounding_rewrite_critique,
)
from src.generation.letter_opening import role_opening
from src.generation.misattribution_repair import (
    MisattributionRepairResult,
    _build_messages,
    repair_misattributed_sentences,
)
from src.generation.selector import SelectionOutput
from src.models.job_listing import JobListing, JobSource
from src.models.user_profile import (
    ContactInfo,
    Project,
    UserProfile,
    WorkExperience,
)

WORK_PARAGRAPH = (
    "At Acme Securities, I built internal APIs. "
    "I also built Project Atlas, a housing search tool. "
    "This project helped residents find housing."
)
LETTER = (
    "Dear Hiring Manager,\n\n"
    "I am applying for the Software Engineer role at Acme Securities.\n\n"
    f"{WORK_PARAGRAPH}\n\n"
    "I would welcome a conversation.\n\n"
    "Sincerely,\nAlex Example"
)


def make_profile() -> UserProfile:
    """
    Create a synthetic profile with one employer and two made-up projects.

    Returns:
        A profile with Acme Securities, Project Atlas and Project Beacon.
    """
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
    """
    Create a synthetic target job.

    Returns:
        A job listing at Acme Securities.
    """
    return JobListing(
        title="Software Engineer",
        company="Acme Securities",
        job_id="misattribution-test",
        source=JobSource.MANUAL,
        description="Build reliable software.",
    )


def make_selection() -> SelectionOutput:
    """
    Create a synthetic selection result.

    Returns:
        A selection that picks Project Atlas.
    """
    return SelectionOutput(
        selected_projects=[{"name": "Project Atlas", "reason": "Personal project"}],
        keywords_to_emphasize=["Python"],
        key_achievements=["Built Project Atlas"],
        summary_suggestion="Software engineer",
        raw_response="",
    )


def make_validation(sentence: str) -> CoverLetterValidationResult:
    """
    Create a synthetic hard-fail validation result.

    Args:
        sentence: The misattributed sentence of the finding.

    Returns:
        A validation result with one misattribution finding.
    """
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


def repair_with_reply(reply: str) -> MisattributionRepairResult:
    """
    Run the paragraph repair on LETTER with one stubbed model reply.

    Args:
        reply: Raw text that the stubbed router returns.

    Returns:
        The repair result.
    """
    router = Mock()
    router.generate.return_value = Mock(content=reply)
    findings = flag_project_employer_misattribution(LETTER, make_profile(), make_job())
    assert findings, "the test letter must start with a misattribution"
    return repair_misattributed_sentences(
        router=router,
        content=LETTER,
        findings=findings,
        profile=make_profile(),
        job=make_job(),
        model="qwen2.5:7b",
    )


def test_findings_include_project_and_employer() -> None:
    """The misattribution finding carries structured project and employer names."""
    sentence = "During my internship at Acme Securities, I built Project Atlas."
    findings = flag_project_employer_misattribution(sentence, make_profile())

    assert findings
    assert findings[0]["project"] == "Project Atlas"
    assert findings[0]["employer"] == "Acme Securities"


def test_workplace_critique_line_names_the_project() -> None:
    """D3: project_as_workplace findings get the workplace critique line."""
    validation = CoverLetterValidationResult(
        is_valid=False,
        score=50,
        issues=[CoverLetterIssue.PROJECT_EMPLOYER_MISATTRIBUTION],
        word_count=12,
        structure_score=100,
        content_score=100,
        tone_score=100,
        recommendation="reject",
        details={
            "project_employer_misattribution": [
                {
                    "sentence": (
                        "At Finch Classifier, I applied supervised fine-tuning."
                    ),
                    "project": "Finch Classifier",
                    "employer": "",
                    "kind": "project_as_workplace",
                }
            ],
        },
    )
    critique = build_grounding_rewrite_critique(validation)
    assert (
        "Finch Classifier is the candidate's own project, not a workplace." in critique
    )
    assert "in my Finch Classifier project" in critique


def test_employer_critique_line_is_unchanged() -> None:
    """D3: employer-kind findings keep the existing critique wording."""
    validation = make_validation(
        "During my internship at Acme Securities, I built Project Atlas."
    )
    critique = build_grounding_rewrite_critique(validation)
    assert "It was not done at" in critique
    assert "not a workplace" not in critique


def test_repair_prompt_warns_against_writing_project_as_workplace() -> None:
    """D4: the repair prompt names the project and forbids at-project wording."""
    findings = [
        {
            "sentence": "At Project Atlas, I tested housing search rules.",
            "project": "Project Atlas",
            "employer": "",
            "kind": "project_as_workplace",
        }
    ]
    messages = _build_messages(
        content=LETTER,
        paragraph="At Project Atlas, I tested housing search rules.",
        findings=findings,
        employers=["Acme Securities"],
    )
    user = messages[1].content
    assert "Do not write a project as a workplace" in user
    assert 'example "at Project Atlas"' in user
    assert "Project Atlas" in user


def test_critique_names_project_and_employer() -> None:
    """The grounding critique names both project and employer."""
    sentence = "During my internship at Acme Securities, I built Project Atlas."
    validation = make_validation(sentence)

    critique = build_grounding_rewrite_critique(validation)

    assert "Project Atlas" in critique
    assert "Acme Securities" in critique


def test_critique_asks_for_a_separate_project_paragraph() -> None:
    """The critique tells the rewrite to move the project to its own paragraph."""
    validation = make_validation(
        "During my internship at Acme Securities, I built Project Atlas."
    )

    critique = build_grounding_rewrite_critique(validation)

    assert "own paragraph" in critique
    assert "own sentence" not in critique


def test_paragraph_repair_splits_work_and_project() -> None:
    """A flagged paragraph becomes a work paragraph and a project paragraph."""
    result = repair_with_reply(
        "WORK: At Acme Securities, I built internal APIs.\n"
        "PROJECT: I built Project Atlas, a personal housing search tool that "
        "helped residents find housing."
    )

    assert result.paragraphs == 1
    assert result.sentences >= 2
    assert result.fixed == result.sentences
    assert (
        "At Acme Securities, I built internal APIs.\n\nI built Project Atlas"
        in result.content
    )
    assert WORK_PARAGRAPH not in result.content
    assert not flag_project_employer_misattribution(
        result.content, make_profile(), make_job()
    )


def test_paragraph_repair_keeps_the_rest_of_the_letter() -> None:
    """Paragraphs without a finding stay as they are."""
    result = repair_with_reply(
        "WORK: At Acme Securities, I built internal APIs.\n"
        "PROJECT: I built Project Atlas, a personal housing search tool."
    )

    assert result.content.startswith(
        "Dear Hiring Manager,\n\n"
        "I am applying for the Software Engineer role at Acme Securities.\n\n"
    )
    assert result.content.endswith(
        "I would welcome a conversation.\n\nSincerely,\nAlex Example"
    )


def test_work_none_leaves_only_the_project_paragraph() -> None:
    """WORK: NONE drops the work part and keeps the project paragraph."""
    result = repair_with_reply(
        "WORK: NONE\nPROJECT: I built Project Atlas, a personal housing search tool."
    )

    assert result.fixed >= 2
    assert "At Acme Securities, I built internal APIs." not in result.content
    assert "I built Project Atlas, a personal housing search tool." in result.content


@pytest.mark.parametrize("work", ["I built internal APIs at Acme Securities.", "NONE"])
def test_repair_keeps_the_first_sentence_of_the_app(work: str) -> None:
    """The model does not see the opening in the paragraph and cannot drop it."""
    job = make_job().model_copy(update={"company": "Northwind Labs"})
    opening = role_opening(job.title, job.company)
    letter = f"{opening} {WORK_PARAGRAPH}\n\nI would welcome a conversation."
    router = Mock()
    router.generate.return_value = Mock(
        content=f"WORK: {work}\nPROJECT: I built Project Atlas, a housing search tool."
    )

    result = repair_misattributed_sentences(
        router=router,
        content=letter,
        findings=flag_project_employer_misattribution(letter, make_profile(), job),
        profile=make_profile(),
        job=job,
    )

    assert result.fixed
    assert result.content.startswith(f"{opening} I built")
    assert result.content.count(opening) == 1
    prompt = router.generate.call_args.kwargs["messages"][1].content
    assert opening not in prompt.split("PARAGRAPH TO SPLIT:")[1]


def test_project_block_that_names_the_employer_is_not_used() -> None:
    """A project paragraph that still names the employer keeps the old paragraph."""
    result = repair_with_reply(
        "WORK: At Acme Securities, I built internal APIs.\n"
        "PROJECT: I built Project Atlas. Acme Securities staff used it."
    )

    assert result.content == LETTER
    assert result.fixed == 0


def test_reply_in_the_wrong_format_leaves_the_letter_unchanged() -> None:
    """A reply without the WORK and PROJECT blocks changes nothing."""
    result = repair_with_reply("Sure, here is a better paragraph about Atlas.")

    assert result.content == LETTER
    assert result.applied is True
    assert result.fixed == 0


def test_split_that_adds_a_hard_fail_issue_is_not_used() -> None:
    """A project paragraph with an unsupported technology keeps the old paragraph."""
    result = repair_with_reply(
        "WORK: At Acme Securities, I built internal APIs.\n"
        "PROJECT: I built Project Atlas with TensorFlow."
    )

    assert result.content == LETTER


def test_repair_runs_only_after_misattribution_survives_full_rewrite() -> None:
    """The repair step is gated by the surviving project-employer issue."""
    validation = make_validation(
        "During my internship at Acme Securities, I built Project Atlas."
    )
    assert CoverLetterIssue.PROJECT_EMPLOYER_MISATTRIBUTION in validation.issues
