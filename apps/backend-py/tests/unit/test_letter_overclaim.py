"""
Tests for unsupported overclaims in generated cover letters.
"""

import json
from datetime import datetime
from pathlib import Path
from typing import Optional

from src.generation.cover_letter_validator import (
    HARD_FAIL_ISSUES,
    CoverLetterIssue,
    CoverLetterValidator,
    build_grounding_rewrite_critique,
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


def make_profile(*, deployed_to_production: bool = False) -> UserProfile:
    """Create a made-up profile for overclaim tests."""
    project_highlights = [
        "Built an image classifier with Python",
    ]
    if deployed_to_production:
        project_highlights.append("Deployed the model to production")

    return UserProfile(
        name="Avery Example",
        contact=ContactInfo(email="avery@example.com", location="Singapore"),
        summary="Machine learning graduate",
        skills=[Skill(name="Python", category=SkillCategory.PROGRAMMING_LANGUAGE)],
        projects=[
            Project(
                name="Project Atlas",
                description="Built an image classification project",
                technologies=["Python", "PyTorch"],
                highlights=project_highlights,
            )
        ],
    )


def make_job(*, title: str = "Graduate Machine Learning Engineer") -> JobListing:
    """Create a made-up target job for overclaim tests."""
    return JobListing(
        title=title,
        company="Acme Securities",
        job_id="letter-overclaim-test",
        source=JobSource.MANUAL,
        description="Build machine learning software with Python.",
    )


def make_selection() -> SelectionOutput:
    """Create a selection result for the made-up profile."""
    return SelectionOutput(
        selected_projects=[
            {"name": "Project Atlas", "reason": "Image classification experience"}
        ],
        keywords_to_emphasize=["Python", "PyTorch"],
        key_achievements=["Built an image classifier with Python"],
        summary_suggestion="Machine learning graduate",
        raw_response="",
    )


def validate_letter(
    content: str,
    *,
    profile: Optional[UserProfile] = None,
    title: str = "Graduate Machine Learning Engineer",
):
    """
    Validate one made-up cover letter with no LLM router.

    Args:
        content: Cover-letter text to validate.
        profile: Optional candidate profile. The made-up profile is used by default.
        title: Job title for the validation context.

    Returns:
        The deterministic cover-letter validation result.
    """
    letter = GeneratedCoverLetter(
        content=content,
        highlighted_experiences=[],
        word_count=len(content.split()),
        model_used="test",
    )
    return CoverLetterValidator().validate(
        letter,
        make_job(title=title),
        profile or make_profile(),
        make_selection(),
    )


def load_demo_profile() -> UserProfile:
    """
    Load the committed demo profile as a UserProfile.

    Args:
        None.

    Returns:
        The made-up demo candidate profile.
    """
    backend_dir = Path(__file__).resolve().parents[2]
    repo_dir = backend_dir.parent.parent
    seed_path = repo_dir / "apps/frontend-ts/src/demo/seed/profile.json"
    seed = json.loads(seed_path.read_text(encoding="utf-8"))

    projects = [
        Project(
            name=item["name"],
            description=item["description"],
            technologies=item.get("technologies", []),
            highlights=item.get("highlights", []),
            role=item.get("role"),
            start_date=(
                datetime.fromisoformat(item["start_date"])
                if item.get("start_date")
                else None
            ),
            end_date=(
                datetime.fromisoformat(item["end_date"])
                if item.get("end_date")
                else None
            ),
        )
        for item in seed.get("projects", [])
    ]
    skills = [
        Skill(
            name=item["name"],
            category=SkillCategory(item["category"]),
        )
        for item in seed.get("skills", [])
    ]
    contact = seed["contact_info"]
    return UserProfile(
        name=contact["name"],
        contact=ContactInfo(
            email=contact["email"],
            location=contact.get("location"),
        ),
        summary="Fictional machine learning candidate",
        skills=skills,
        projects=projects,
    )


def test_unsupported_deploying_claim_is_added_and_hard_fails():
    """A deployment claim absent from the CV triggers the new hard issue."""
    sentence = "I gained experience preparing data pipelines and deploying models into production."
    result = validate_letter(
        "I am excited to apply for this role at Acme Securities. "
        + sentence
        + " I look forward to discussing this opportunity. "
        + "Thank you for considering my application."
    )

    assert CoverLetterIssue.UNSUPPORTED_OVERCLAIM in result.issues
    assert CoverLetterIssue.UNSUPPORTED_OVERCLAIM in HARD_FAIL_ISSUES
    assert any(
        item["sentence"].rstrip(".!?") == sentence.rstrip(".!?")
        and "production" in item["words"]
        for item in result.details["unsupported_overclaims"]
    )


def test_deployed_to_production_in_cv_does_not_overclaim():
    """A CV sentence with deployed-to-production facts grounds the claim."""
    sentence = "I gained experience preparing data pipelines and deploying models into production."
    result = validate_letter(
        sentence, profile=make_profile(deployed_to_production=True)
    )

    assert CoverLetterIssue.UNSUPPORTED_OVERCLAIM not in result.issues


def test_deployed_deployment_word_family_is_grounded():
    """Deployed and deployment belong to the same grounding word family."""
    sentence = "I have experience with model deployment work."
    result = validate_letter(
        sentence,
        profile=make_profile(deployed_to_production=True),
    )

    assert CoverLetterIssue.UNSUPPORTED_OVERCLAIM not in result.issues


def test_deployment_job_title_grounds_deployment_word():
    """A job title supplies grounding vocabulary for an overclaim word."""
    sentence = "I have experience with deployment work."
    result = validate_letter(sentence, title="Deployment Engineer")

    assert CoverLetterIssue.UNSUPPORTED_OVERCLAIM not in result.issues


def test_plan_to_deploy_is_skipped_as_non_claim():
    """A plan or interest sentence is not a claim about the CV."""
    result = validate_letter("I hope to learn how to deploy models.")

    assert CoverLetterIssue.UNSUPPORTED_OVERCLAIM not in result.issues


def test_rewrite_critique_names_sentence_and_overclaim_words():
    """The grounding critique identifies the unsupported sentence and words."""
    sentence = "I gained experience deploying models into production."
    result = validate_letter(sentence)

    critique = build_grounding_rewrite_critique(result)

    assert sentence.rstrip(".!?") in critique
    assert "production" in critique


def test_unsupported_overclaim_issue_is_a_hard_fail():
    """The new issue belongs to the validator hard-fail set."""
    assert CoverLetterIssue.UNSUPPORTED_OVERCLAIM in HARD_FAIL_ISSUES


def test_demo_letter_validates_as_unsupported_overclaim_and_reject():
    """The demo letter is rejected without an LLM because its claim is unsupported."""
    backend_dir = Path(__file__).resolve().parents[2]
    repo_dir = backend_dir.parent.parent
    seed_path = repo_dir / "apps/frontend-ts/src/demo/seed/letter.json"
    seed = json.loads(seed_path.read_text(encoding="utf-8"))
    content = seed["cover_letter"]["content"]

    profile = load_demo_profile()
    result = validate_letter(content, profile=profile)

    assert CoverLetterIssue.UNSUPPORTED_OVERCLAIM in result.issues
    assert result.recommendation == "reject"
