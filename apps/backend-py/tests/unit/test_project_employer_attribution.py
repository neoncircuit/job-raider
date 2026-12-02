"""
Red tests for project-employer attribution in cover letters.

All profiles and letters are synthetic. No saved letters or data files are read.
"""

from __future__ import annotations

from datetime import datetime

from src.generation.cover_letter_grounding import (
    flag_project_employer_misattribution,
)
from src.generation.cover_letter_validator import (
    CoverLetterIssue,
    CoverLetterValidationResult,
    build_grounding_rewrite_critique,
)
from src.generation.cover_letter_writer import (
    _CLASSIC_COVER_LETTER_RULES,
    _COVER_LETTER_RULES,
    CoverLetterWriter,
)
from src.models.user_profile import (
    ContactInfo,
    Project,
    UserProfile,
    WorkExperience,
)


def _profile(*, with_experience: bool = True) -> UserProfile:
    """Build a synthetic profile for project attribution tests."""
    experience = []
    if with_experience:
        experience = [
            WorkExperience(
                title="Software Intern",
                company="Acme Labs",
                start_date=datetime(2024, 1, 1),
                end_date=datetime(2024, 6, 1),
                highlights=["Tested APIs"],
            )
        ]
    return UserProfile(
        name="Alex Example",
        contact=ContactInfo(email="alex@example.com", location="Singapore"),
        experience=experience,
        projects=[
            Project(
                name="Project Atlas",
                description="A personal housing search tool",
                highlights=["Helped interns find housing"],
            )
        ],
    )


def test_internship_at_acme_is_flagged() -> None:
    """An internship sentence must not place a personal project at Acme Labs."""
    findings = flag_project_employer_misattribution(
        "During my internship at Acme Labs, I built Project Atlas.",
        _profile(),
    )
    assert findings
    assert "Project Atlas" in findings[0]["sentence"]


def test_as_an_intern_is_flagged() -> None:
    """The whole-word 'intern' term is an employer term only with experience."""
    findings = flag_project_employer_misattribution(
        "As an intern, I developed Project Atlas.",
        _profile(),
    )
    assert findings


def test_separate_sentences_are_not_flagged() -> None:
    """An employer sentence and a later project sentence stay separate."""
    findings = flag_project_employer_misattribution(
        "At Acme Labs I tested APIs. Separately, I built Project Atlas.",
        _profile(),
    )
    assert findings == []


def test_sentence_that_marks_the_project_as_separate_is_not_flagged() -> None:
    """Words such as 'outside' or 'in addition to' keep the work separate."""
    for sentence in (
        "Outside my internship, I built Project Atlas.",
        "Beyond my internship at Acme Labs, I also built Project Atlas.",
        "In addition to my internship, I built Project Atlas.",
        "Apart from my work at Acme Labs, I built Project Atlas.",
    ):
        assert flag_project_employer_misattribution(sentence, _profile()) == []


def test_project_text_names_employer_is_not_flagged() -> None:
    """A project description that names the employer is allowed."""
    profile = _profile()
    profile.projects[0].description = "Built for Acme Labs to help interns find housing"
    findings = flag_project_employer_misattribution(
        "At Acme Labs I built Project Atlas.",
        profile,
    )
    assert findings == []


def test_no_experience_means_intern_words_are_not_employer_terms() -> None:
    """Intern words do not count when the profile has no work experience."""
    findings = flag_project_employer_misattribution(
        "I built Project Atlas to help interns find housing.",
        _profile(with_experience=False),
    )
    assert findings == []


def test_internship_is_whole_word_only() -> None:
    """Internship matching does not match longer words such as 'internshipx'."""
    findings = flag_project_employer_misattribution(
        "I built Project Atlas for internshipx housing.",
        _profile(),
    )
    assert findings == []


def test_both_rule_sets_contain_attribution_rule() -> None:
    """Modern and classic prompts contain the project attribution rule."""
    phrase = "Projects are personal or academic work"
    assert phrase in _COVER_LETTER_RULES
    assert phrase in _CLASSIC_COVER_LETTER_RULES


def test_profile_context_labels_projects_as_separate() -> None:
    """Profile context identifies projects as personal or academic work."""
    writer = object.__new__(CoverLetterWriter)
    context = writer._prepare_profile_context(_profile())
    assert "Projects (personal or academic work, not done at any job above):" in context


def test_validator_issue_and_critique_name_sentence() -> None:
    """The validator issue and rewrite critique name the misattributed sentence."""
    sentence = "During my internship at Acme Labs, I built Project Atlas."
    validation = CoverLetterValidationResult(
        is_valid=False,
        score=50,
        issues=[CoverLetterIssue.PROJECT_EMPLOYER_MISATTRIBUTION],
        word_count=12,
        structure_score=100,
        content_score=100,
        tone_score=100,
        recommendation="reject",
        details={"project_employer_misattribution": [{"sentence": sentence}]},
    )
    assert CoverLetterIssue.PROJECT_EMPLOYER_MISATTRIBUTION in validation.issues
    critique = build_grounding_rewrite_critique(validation)
    assert sentence in critique
    assert "separate work" in critique
