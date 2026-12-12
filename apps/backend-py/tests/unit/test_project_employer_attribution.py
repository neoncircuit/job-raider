"""
Red tests for project-employer attribution in cover letters.

All profiles and letters are synthetic. No saved letters or data files are read.
"""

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
    collect_hard_fail_issues,
)
from src.generation.cover_letter_writer import (
    _CLASSIC_COVER_LETTER_RULES,
    _COVER_LETTER_RULES,
    CoverLetterWriter,
)
from src.generation.selector import SelectionOutput
from src.generation.stock_phrase_polish import remove_em_dashes
from src.llm.base import LLMResponse
from src.models.job_listing import JobListing, JobSource
from src.models.user_profile import (
    ContactInfo,
    Project,
    Skill,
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


def test_bracketed_employer_full_name_and_alias_are_flagged() -> None:
    """Acme Securities (AcmeCapital) is checked under both name variants."""
    profile = _profile()
    profile.experience[0].company = "Acme Securities (AcmeCapital)"
    for sentence in (
        "At Acme Securities, I built Project Beacon.",
        "At AcmeCapital, I built Project Beacon.",
    ):
        project_profile = profile.model_copy(deep=True)
        project_profile.projects = [
            Project(name="Project Beacon", description="A personal policy engine")
        ]
        findings = flag_project_employer_misattribution(sentence, project_profile)
        assert findings


def test_paragraph_scope_flags_later_project_sentence() -> None:
    """An employer statement and a later project sentence stay in scope."""
    profile = _profile()
    profile.experience[0].company = "Acme Securities"
    profile.projects = [
        Project(name="Project Beacon", description="A personal policy engine")
    ]
    findings = flag_project_employer_misattribution(
        "My role as an Analyst Programmer at Acme Securities involved root cause analysis. "
        "Using Python, I built a policy engine for Project Beacon.",
        profile,
    )
    assert any("Project Beacon" in item["sentence"] for item in findings)


def test_separately_in_later_paragraph_sentence_is_not_flagged() -> None:
    """A clear separate-work marker avoids paragraph-scope attribution."""
    profile = _profile()
    profile.experience[0].company = "Acme Securities"
    profile.projects = [
        Project(name="Project Beacon", description="A personal policy engine")
    ]
    findings = flag_project_employer_misattribution(
        "My role as an Analyst Programmer at Acme Securities involved root cause analysis. "
        "Separately, I built Project Beacon.",
        profile,
    )
    assert findings == []


def test_project_in_different_paragraph_is_not_flagged() -> None:
    """A project in a blank-line-separated paragraph is outside employer scope."""
    profile = _profile()
    profile.experience[0].company = "Acme Securities"
    profile.projects = [
        Project(name="Project Beacon", description="A personal policy engine")
    ]
    findings = flag_project_employer_misattribution(
        "My role at Acme Securities involved root cause analysis.\n\n"
        "Using Python, I built Project Beacon.",
        profile,
    )
    assert findings == []


def test_target_company_project_sentence_is_flagged() -> None:
    """A project is not placed at the company receiving the letter."""
    profile = _profile(with_experience=False)
    profile.projects = [
        Project(name="Project Atlas", description="A personal offline search system")
    ]
    job = JobListing(
        title="Data Engineer",
        company="Target Corp",
        job_id="target-1",
        source=JobSource.MANUAL,
    )
    findings = flag_project_employer_misattribution(
        "I developed an offline search system at Target Corp through Project Atlas.",
        profile,
        job=job,
    )
    assert findings


def test_target_company_sentence_without_project_is_not_flagged() -> None:
    """Company interest without a project is not a project attribution."""
    profile = _profile(with_experience=False)
    job = JobListing(
        title="Data Engineer",
        company="Target Corp",
        job_id="target-1",
        source=JobSource.MANUAL,
    )
    findings = flag_project_employer_misattribution(
        "I want to contribute to Target Corp's mission.",
        profile,
        job=job,
    )
    assert findings == []


def test_project_linked_to_target_needs_is_not_flagged() -> None:
    """Tying a project to the target's needs is not a claim of past work there."""
    profile = _profile(with_experience=False)
    profile.projects = [
        Project(name="Project Atlas", description="A personal offline search system")
    ]
    job = JobListing(
        title="Data Engineer",
        company="Target Corp",
        job_id="target-1",
        source=JobSource.MANUAL,
    )
    for sentence in (
        "Project Atlas, built with Python, aligns with Target Corp's focus on search.",
        "Project Atlas, which I wrote in Python, fits Target Corp well.",
        "My work on Project Atlas is a good fit for Target Corp's mission.",
    ):
        assert flag_project_employer_misattribution(sentence, profile, job=job) == []
    assert flag_project_employer_misattribution(
        "I built Project Atlas for Target Corp.", profile, job=job
    )


def test_remove_em_dashes_drops_a_leading_dash() -> None:
    """A dash at the start of a line is removed, not turned into a comma."""
    assert remove_em_dashes("— Built an API") == "Built an API"
    assert remove_em_dashes("Intro\n— Built an API") == "Intro\nBuilt an API"


def test_profile_employer_target_rule_does_not_double_count() -> None:
    """When Target Corp is a profile employer, the employer rule owns the sentence."""
    profile = _profile()
    profile.experience[0].company = "Target Corp"
    profile.projects = [
        Project(name="Project Atlas", description="A personal search system")
    ]
    job = JobListing(
        title="Data Engineer",
        company="Target Corp",
        job_id="target-1",
        source=JobSource.MANUAL,
    )
    findings = flag_project_employer_misattribution(
        "At Target Corp, I built Project Atlas.",
        profile,
        job=job,
    )
    assert findings


def test_remove_em_dashes_preserves_other_dashes() -> None:
    """Em dashes become commas, while en dashes and hyphens stay unchanged."""
    assert remove_em_dashes("systems—a key aspect") == "systems, a key aspect"
    assert remove_em_dashes("systems — a key aspect") == "systems, a key aspect"
    assert remove_em_dashes("2024–2025") == "2024–2025"
    assert remove_em_dashes("full-stack") == "full-stack"


def test_write_and_rewrite_remove_em_dashes_from_stub_replies() -> None:
    """First draft and rewrite return text without em dashes."""
    router = Mock()
    router.generate.return_value = LLMResponse(
        content="Reliability is systems—a key aspect of the mission.",
        model="test-model",
        provider="ollama",
        tokens_used=10,
        cost=0.0,
    )
    writer = CoverLetterWriter(router)
    profile = _profile()
    job = JobListing(
        title="Data Engineer",
        company="Target Corp",
        job_id="target-1",
        source=JobSource.MANUAL,
    )
    selection = SelectionOutput(
        selected_projects=[],
        keywords_to_emphasize=[],
        key_achievements=[],
        summary_suggestion="",
        raw_response="",
    )
    draft = writer.write(job, profile, selection)
    assert "—" not in draft.content

    from src.generation.cover_letter_writer import GeneratedCoverLetter

    original = GeneratedCoverLetter(
        content="Original letter",
        highlighted_experiences=[],
        word_count=2,
        model_used="test-model",
        provider_used="ollama",
    )
    rewritten = writer.rewrite(job, profile, selection, original, "Fix it")
    assert "—" not in rewritten.content


def test_em_dash_rules_and_critique_text() -> None:
    """Both prompt rule sets prohibit em dashes and critique text does not use them."""
    assert "Do not use em dashes" in _COVER_LETTER_RULES
    assert "Do not use em dashes" in _CLASSIC_COVER_LETTER_RULES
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
                    "sentence": "During my internship at Acme Labs, I built Project Atlas."
                }
            ]
        },
    )
    critique = build_grounding_rewrite_critique(validation)
    assert "—" not in critique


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


def _classifier_profile() -> UserProfile:
    """Profile with an internship and a project the letter may describe unnamed."""
    profile = _profile()
    profile.experience[0].highlights = [
        "Built a gradient boosting forecast in scikit-learn for parcel volume."
    ]
    profile.projects = [
        Project(
            name="Plant Disease Classifier",
            description="An image classifier for leaf diseases, trained in PyTorch.",
            highlights=["Reached 91% accuracy on a held-out set of 2,000 images."],
        )
    ]
    return profile


def test_unnamed_project_described_at_the_internship_is_flagged() -> None:
    """A project described by its own words, not its name, is still found."""
    findings = flag_project_employer_misattribution(
        "During my internship at Acme Labs, I developed an image classifier for "
        "leaf diseases using PyTorch, achieving 91% accuracy.",
        _classifier_profile(),
    )
    assert findings
    assert "Plant Disease Classifier" in findings[0]["reason"]


def test_internship_work_described_in_its_own_words_is_not_flagged() -> None:
    """The internship's own work does not match a project."""
    assert (
        flag_project_employer_misattribution(
            "During my internship at Acme Labs, I built a gradient boosting "
            "forecast in scikit-learn for parcel volume.",
            _classifier_profile(),
        )
        == []
    )


def test_skill_words_alone_do_not_identify_a_project() -> None:
    """Shared skills such as Python and data pipelines do not name a project."""
    profile = _classifier_profile()
    profile.skills = [Skill(name="Python"), Skill(name="Data Pipelines")]
    profile.projects[0].description = (
        "An image classifier for leaf diseases with Python data pipelines."
    )
    assert (
        flag_project_employer_misattribution(
            "During my internship at Acme Labs, I used Python for data pipelines.",
            profile,
        )
        == []
    )


def test_unnamed_project_without_an_employer_is_not_flagged() -> None:
    """Describing the project with no employer term is fine."""
    assert (
        flag_project_employer_misattribution(
            "I developed an image classifier for leaf diseases using PyTorch.",
            _classifier_profile(),
        )
        == []
    )


def _finch_classifier_profile() -> UserProfile:
    """
    Profile for workplace-wording and target-role tests (handoff names).

    Returns:
        Harbor Finch employer, Finch Classifier and Campus Queue projects.
    """
    return UserProfile(
        name="Alex Example",
        contact=ContactInfo(email="alex@example.com", location="Singapore"),
        experience=[
            WorkExperience(
                title="Software Intern",
                company="Harbor Finch",
                start_date=datetime(2024, 1, 1),
                end_date=datetime(2024, 6, 1),
                highlights=["Added queue tests"],
            )
        ],
        projects=[
            Project(
                name="Finch Classifier",
                description="Supervised fine-tuning for classification.",
                highlights=["Improved precision on a held-out set."],
            ),
            Project(
                name="Campus Queue",
                description="A Java application for queue rules.",
                highlights=["Added tests for queue rules."],
            ),
        ],
    )


def _copperline_job() -> JobListing:
    """Target job at Copperline Transit for target-company rule tests."""
    return JobListing(
        title="Product Engineer",
        company="Copperline Transit",
        job_id="copperline-1",
        source=JobSource.MANUAL,
    )


def _finding_kinds(findings: list[dict[str, object]]) -> list[str]:
    """Return the kind field of each finding, defaulting to employer."""
    return [str(item.get("kind") or "employer") for item in findings]


@pytest.mark.parametrize(
    ("sentence", "expected_kind"),
    [
        (
            "At Finch Classifier, I applied supervised fine-tuning to improve precision.",
            "project_as_workplace",
        ),
        (
            "In my role at Campus Queue, a Java application, I added tests for queue rules.",
            "project_as_workplace",
        ),
        (
            "Similarly, at the Finch Classifier, I used fine-tuning.",
            "project_as_workplace",
        ),
    ],
)
def test_project_written_as_workplace_is_flagged(
    sentence: str, expected_kind: str
) -> None:
    """D1: workplace wording before the project name is a misattribution."""
    findings = flag_project_employer_misattribution(
        sentence, _finch_classifier_profile()
    )
    assert len(findings) == 1
    assert findings[0]["kind"] == expected_kind
    assert findings[0]["employer"] == ""
    assert findings[0]["project"] in {"Finch Classifier", "Campus Queue"}


@pytest.mark.parametrize(
    "sentence",
    [
        "While looking at Finch Classifier errors, I found a labeling bug.",
        "In my Finch Classifier project, I applied fine-tuning.",
        "Outside my internship, at Finch Classifier I applied fine-tuning.",
    ],
)
def test_project_workplace_exclusions_are_not_flagged(sentence: str) -> None:
    """D1: looking-at, in-my-project, and separate-work sentences stay clean."""
    assert (
        flag_project_employer_misattribution(sentence, _finch_classifier_profile())
        == []
    )


def test_employer_sentence_stays_employer_kind() -> None:
    """Harbor Finch with Campus Queue in the same sentence uses the employer rule."""
    findings = flag_project_employer_misattribution(
        "At Harbor Finch, I added tests for queue rules in Campus Queue.",
        _finch_classifier_profile(),
    )
    assert findings
    assert _finding_kinds(findings) == ["employer"]
    assert findings[0]["employer"] == "Harbor Finch"


@pytest.mark.parametrize(
    "sentence",
    [
        (
            "I am applying for the Product Engineer role at Copperline Transit, "
            "using my experience with Campus Queue."
        ),
        (
            "Dear Hiring Manager at Copperline Transit, Campus Queue taught me "
            "to test queue rules."
        ),
    ],
)
def test_target_role_application_lines_are_not_flagged(sentence: str) -> None:
    """D2: the job applied for must not read as past work at the target company."""
    assert (
        flag_project_employer_misattribution(
            sentence, _finch_classifier_profile(), job=_copperline_job()
        )
        == []
    )


def test_target_for_company_past_work_is_still_flagged() -> None:
    """D2: a real for-target claim is unchanged."""
    findings = flag_project_employer_misattribution(
        "I built Campus Queue for Copperline Transit.",
        _finch_classifier_profile(),
        job=_copperline_job(),
    )
    assert findings
    assert findings[0]["employer"] == "Copperline Transit"


@pytest.mark.parametrize(
    "sentence",
    [
        (
            "My work on Campus Queue is directly relevant to the work you will "
            "be doing at Copperline Transit."
        ),
        (
            "I added tests in Campus Queue, which would help ensure reliable "
            "results at Copperline Transit."
        ),
        "Campus Queue gave me skills that are valuable at Copperline Transit.",
        (
            "I wrote Campus Queue with Python, much like the systems used at "
            "Copperline Transit."
        ),
        (
            "Campus Queue shows my care for data quality, a key need for "
            "Copperline Transit."
        ),
        (
            "I am eager to continue building queue tools like Campus Queue at "
            "Copperline Transit."
        ),
        (
            "Campus Queue positions me well for the role of Platform Engineer "
            "at Copperline Transit."
        ),
    ],
)
def test_target_relevance_lines_are_not_past_work(sentence: str) -> None:
    """A project linked to the target company's needs is not past work there."""
    assert (
        flag_project_employer_misattribution(
            sentence, _finch_classifier_profile(), job=_copperline_job()
        )
        == []
    )


@pytest.mark.parametrize(
    "sentence",
    [
        "I developed a queue tool at Copperline Transit through Campus Queue.",
        "At Copperline Transit, I built Campus Queue.",
        "While at Copperline Transit, I extended Campus Queue.",
        "During my time at Copperline Transit, I tested Campus Queue.",
    ],
)
def test_target_past_work_lines_stay_flagged(sentence: str) -> None:
    """A clause that states past work at the target company stays flagged."""
    findings = flag_project_employer_misattribution(
        sentence, _finch_classifier_profile(), job=_copperline_job()
    )
    assert findings
    assert findings[0]["employer"] == "Copperline Transit"


def test_project_name_equal_employer_name_skips_workplace_kind() -> None:
    """When the project name is also an employer name, only the employer finding applies."""
    profile = _finch_classifier_profile()
    profile.projects = [
        Project(name="Harbor Finch", description="A personal scheduling tool."),
    ]
    findings = flag_project_employer_misattribution(
        "At Harbor Finch, I extended the Harbor Finch dashboard.",
        profile,
    )
    assert "project_as_workplace" not in _finding_kinds(findings)


def test_misattribution_triggers_the_grounding_rewrite() -> None:
    """The service rewrites a letter only for hard-fail issues; this is one."""
    assert collect_hard_fail_issues(
        [CoverLetterIssue.PROJECT_EMPLOYER_MISATTRIBUTION]
    ) == [CoverLetterIssue.PROJECT_EMPLOYER_MISATTRIBUTION]
