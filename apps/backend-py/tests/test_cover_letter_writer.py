"""
Tests for CoverLetterWriter.

Unit tests for the cover letter generation functionality including
LLM-based generation, fallback behavior, and content quality checks.
"""

from datetime import datetime
from unittest.mock import Mock

import pytest

from src.generation.cover_letter_writer import (
    _CLASSIC_COVER_LETTER_SYSTEM,
    _COVER_LETTER_SYSTEM,
    _DOMAIN_MISMATCH_RULES,
    _MISSION_ABSENT_RULES,
    _MISSION_PRESENT_RULES,
    _SHARED_GROUNDING_MARKERS,
    CoverLetterWriter,
    GeneratedCoverLetter,
    _system_prompt_for_style,
)
from src.generation.selector import SelectionOutput
from src.llm.base import LLMResponse
from src.llm.router import TaskType
from src.models.job_listing import JobListing, JobRequirement, JobSource
from src.models.job_listing import Skill as JobSkill
from src.models.user_profile import (
    ContactInfo,
    Education,
    ProficiencyLevel,
    Project,
    Skill,
    SkillCategory,
    TargetJob,
    UserProfile,
    WorkExperience,
)


@pytest.fixture
def mock_llm_router():
    """Create a mock LLM router."""
    router = Mock()
    router.routes = {
        TaskType.COVER_LETTER_WRITING: Mock(primary_model="qwen2.5:7b"),
    }
    return router


@pytest.fixture
def sample_profile():
    """Create a sample user profile for testing."""
    return UserProfile(
        name="John Doe",
        contact=ContactInfo(
            email="john@example.com",
            location="San Francisco, CA",
        ),
        summary="Software engineer with 5 years of experience",
        skills=[
            Skill(
                name="Python",
                category=SkillCategory.PROGRAMMING_LANGUAGE,
                proficiency=ProficiencyLevel.ADVANCED,
                years_of_experience=5,
            ),
            Skill(
                name="React",
                category=SkillCategory.FRAMEWORK,
                proficiency=ProficiencyLevel.INTERMEDIATE,
                years_of_experience=2,
            ),
        ],
        projects=[
            Project(
                name="E-commerce Platform",
                description="Built a full-stack e-commerce platform",
                technologies=["Python", "Django", "React", "PostgreSQL"],
            ),
            Project(
                name="Task Management App",
                description="A task management application",
                technologies=["JavaScript", "React", "Node.js"],
            ),
        ],
        experience=[
            WorkExperience(
                company="Tech Corp",
                title="Senior Software Engineer",
                location="San Francisco, CA",
                start_date=datetime(2020, 1, 1),
                description="Led development of web applications",
                highlights=[
                    "Reduced API latency by 40%",
                    "Mentored 3 junior developers",
                ],
            ),
        ],
        education=[
            Education(
                school="University of California",
                degree="Bachelor of Science",
                field_of_study="Computer Science",
                end_date=datetime(2018, 5, 1),
            ),
        ],
        target_job=TargetJob(
            keywords=["software engineer", "python", "react"],
            locations=["San Francisco", "Remote"],
        ),
    )


@pytest.fixture
def sample_job():
    """Create a sample job listing for testing."""
    return JobListing(
        title="Senior Python Developer",
        company="TechStartup Inc",
        job_id="test_job_123",
        source=JobSource.MANUAL,
        location="San Francisco, CA",
        description="We are looking for a senior Python developer.",
        requirements=[
            JobRequirement(text="5+ years of Python experience"),
            JobRequirement(text="Experience with Django or Flask"),
        ],
        skills=[
            JobSkill(name="Python"),
            JobSkill(name="Django"),
            JobSkill(name="React"),
        ],
    )


@pytest.fixture
def sample_selection():
    """Create a sample selection output for testing."""
    return SelectionOutput(
        selected_projects=[
            {"name": "E-commerce Platform", "reason": "Uses Python and React"},
            {"name": "Task Management App", "reason": "Demonstrates full-stack skills"},
        ],
        keywords_to_emphasize=["Python", "Django", "React", "API", "full-stack"],
        key_achievements=[
            "Reduced API latency by 40%",
            "Mentored junior developers",
        ],
        summary_suggestion="Experienced Python developer with full-stack expertise",
        raw_response="",
    )


# The app writes this first sentence of a modern letter.
APP_OPENING = "I am applying for the Senior Python Developer role at TechStartup Inc."

SAMPLE_COVER_LETTER = (
    "I am excited to apply for the Senior Python Developer position at "
    "TechStartup Inc. With five years of experience building scalable web "
    "applications, I am confident in my ability to contribute meaningfully "
    "to your engineering team.\n\n"
    "My work on the E-commerce Platform, a full-stack application built with "
    "Python, Django, and React, directly aligns with your requirements. I "
    "reduced API latency by 40% through strategic optimization, demonstrating "
    "both technical depth and a results-driven approach. Additionally, my "
    "experience on the Task Management App further solidified my full-stack "
    "capabilities.\n\n"
    "I would welcome the opportunity to discuss how my background in Python "
    "development and full-stack engineering can benefit TechStartup Inc. "
    "Thank you for considering my application."
)
# The first sentence of the model only repeats the application, so it goes. The
# clause with self-praise gives no new CV fact, so it goes also.
SAMPLE_WITH_APP_OPENING = (
    f"{APP_OPENING} {SAMPLE_COVER_LETTER[SAMPLE_COVER_LETTER.index('With five'):]}"
).replace(", demonstrating both technical depth and a results-driven approach.", ".")


class TestCoverLetterWriter:
    """Test suite for CoverLetterWriter."""

    def test_initialization(self, mock_llm_router):
        """Test CoverLetterWriter initialization."""
        writer = CoverLetterWriter(mock_llm_router)
        assert writer.llm_router == mock_llm_router

    def test_successful_generation(
        self, mock_llm_router, sample_job, sample_profile, sample_selection
    ):
        """Test successful cover letter generation via LLM."""
        mock_llm_router.generate.return_value = LLMResponse(
            content=SAMPLE_COVER_LETTER,
            model="qwen2.5:7b",
            provider="ollama",
            tokens_used=400,
            cost=0.0,
        )

        writer = CoverLetterWriter(mock_llm_router)
        result = writer.write(sample_job, sample_profile, sample_selection)

        assert isinstance(result, GeneratedCoverLetter)
        assert result.content == SAMPLE_WITH_APP_OPENING
        assert result.word_count > 0
        assert result.model_used == "qwen2.5:7b"
        # The writer call, then the stock-phrase polish call: the sample has
        # stock phrases. The mock's answer is not numbered, so the letter stays.
        assert mock_llm_router.generate.call_count == 2
        assert result.stock_phrase_edits == 0

    def test_fallback_on_llm_failure(
        self, mock_llm_router, sample_job, sample_profile, sample_selection
    ):
        """Test fallback cover letter when LLM fails."""
        mock_llm_router.generate.side_effect = Exception("LLM unavailable")

        writer = CoverLetterWriter(mock_llm_router)
        result = writer.write(sample_job, sample_profile, sample_selection)

        assert isinstance(result, GeneratedCoverLetter)
        assert result.model_used == "template_fallback"
        assert result.word_count > 0
        assert sample_job.company in result.content

    def test_word_count_within_bounds(
        self, mock_llm_router, sample_job, sample_profile, sample_selection
    ):
        """Test that generated cover letter has a positive word count."""
        mock_llm_router.generate.return_value = LLMResponse(
            content=SAMPLE_COVER_LETTER,
            model="qwen2.5:7b",
            provider="ollama",
            tokens_used=400,
            cost=0.0,
        )

        writer = CoverLetterWriter(mock_llm_router)
        result = writer.write(sample_job, sample_profile, sample_selection)

        assert result.word_count >= 50
        assert result.word_count <= 500

    def test_company_name_in_content(
        self, mock_llm_router, sample_job, sample_profile, sample_selection
    ):
        """Test that the company name appears in the cover letter."""
        mock_llm_router.generate.return_value = LLMResponse(
            content=SAMPLE_COVER_LETTER,
            model="qwen2.5:7b",
            provider="ollama",
            tokens_used=400,
            cost=0.0,
        )

        writer = CoverLetterWriter(mock_llm_router)
        result = writer.write(sample_job, sample_profile, sample_selection)

        assert sample_job.company in result.content

    def test_job_title_in_content(
        self, mock_llm_router, sample_job, sample_profile, sample_selection
    ):
        """Test that the job title appears in the cover letter."""
        mock_llm_router.generate.return_value = LLMResponse(
            content=SAMPLE_COVER_LETTER,
            model="qwen2.5:7b",
            provider="ollama",
            tokens_used=400,
            cost=0.0,
        )

        writer = CoverLetterWriter(mock_llm_router)
        result = writer.write(sample_job, sample_profile, sample_selection)

        assert sample_job.title in result.content

    def test_highlighted_experiences_extraction(
        self, mock_llm_router, sample_job, sample_profile, sample_selection
    ):
        """Test that highlighted experiences are extracted from content."""
        mock_llm_router.generate.return_value = LLMResponse(
            content=SAMPLE_COVER_LETTER,
            model="qwen2.5:7b",
            provider="ollama",
            tokens_used=400,
            cost=0.0,
        )

        writer = CoverLetterWriter(mock_llm_router)
        result = writer.write(sample_job, sample_profile, sample_selection)

        assert isinstance(result.highlighted_experiences, list)
        assert len(result.highlighted_experiences) >= 1
        assert any(
            "E-commerce Platform" in exp["name"]
            for exp in result.highlighted_experiences
        )

    def test_uses_cover_letter_task_type(
        self, mock_llm_router, sample_job, sample_profile, sample_selection
    ):
        """Test that the correct TaskType is used for routing."""
        mock_llm_router.generate.return_value = LLMResponse(
            content=SAMPLE_COVER_LETTER,
            model="qwen2.5:7b",
            provider="ollama",
            tokens_used=400,
            cost=0.0,
        )

        writer = CoverLetterWriter(mock_llm_router)
        writer.write(sample_job, sample_profile, sample_selection)

        call_kwargs = mock_llm_router.generate.call_args
        assert call_kwargs.kwargs.get("task_type") == TaskType.COVER_LETTER_WRITING

    def test_prepare_job_context(self, mock_llm_router, sample_job, sample_profile):
        """Test job context preparation."""
        writer = CoverLetterWriter(mock_llm_router)
        context = writer._prepare_job_context(sample_job, sample_profile)

        assert "Senior Python Developer" in context
        assert "TechStartup Inc" in context
        assert "Python" in context
        assert "Required Skills:" not in context

    def test_prepare_job_context_omits_jd_only_technologies(
        self, mock_llm_router, sample_job, sample_profile
    ):
        """JD-only stacks must not appear in the writer prompt."""
        sample_job.description = (
            "Need Python plus TensorFlow, AWS, and Kubernetes experience."
        )
        sample_job.skills = list(sample_job.skills) + [
            JobSkill(name="TensorFlow"),
            JobSkill(name="AWS"),
        ]
        writer = CoverLetterWriter(mock_llm_router)
        context = writer._prepare_job_context(sample_job, sample_profile)
        lowered = context.lower()
        assert "python" in lowered
        assert "tensorflow" not in lowered
        assert "aws" not in lowered
        assert "kubernetes" not in lowered

        assert "Senior Python Developer" in context
        assert "TechStartup Inc" in context
        assert "Python" in context

    def test_prepare_profile_context(self, mock_llm_router, sample_profile):
        """Test profile context preparation."""
        writer = CoverLetterWriter(mock_llm_router)
        context = writer._prepare_profile_context(sample_profile)

        assert "John Doe" in context
        assert "Python" in context
        assert "Tech Corp" in context

    def test_prepare_selection_context(
        self, mock_llm_router, sample_selection, sample_profile
    ):
        """Test selection context preparation filters to resume-supported keywords."""
        writer = CoverLetterWriter(mock_llm_router)
        context = writer._prepare_selection_context(sample_selection, sample_profile)

        assert "E-commerce Platform" in context
        assert "Python" in context

    def test_prepare_selection_context_drops_jd_only_keywords(
        self, mock_llm_router, sample_profile
    ):
        """JD-only keywords are not presented as KEYWORDS TO WEAVE IN."""
        selection = SelectionOutput(
            selected_projects=[
                {"name": "E-commerce Platform", "reason": "Python stack"},
            ],
            keywords_to_emphasize=["Python", "TensorFlow", "AWS", "Kubernetes"],
            key_achievements=["Reduced API latency by 40%"],
            summary_suggestion="Python engineer",
            raw_response="",
        )
        writer = CoverLetterWriter(mock_llm_router)
        context = writer._prepare_selection_context(selection, sample_profile)

        assert "KEYWORDS TO WEAVE IN:" in context
        assert "Python" in context
        assert "TensorFlow" not in context
        assert "AWS" not in context
        assert "Kubernetes" not in context

    def test_prepare_job_context_mismatch_note(self, mock_llm_router, sample_profile):
        """Low JD overlap injects a domain-mismatch instruction into job context."""
        job = JobListing(
            title="Facilities Coordinator",
            company="Property Co",
            job_id="fac-writer-1",
            source=JobSource.MANUAL,
            description=(
                "Coordinate vendors, manage work orders, inspect property, "
                "and oversee HVAC contractors."
            ),
            requirements=[
                JobRequirement(text="Manage work orders and vendor contracts"),
            ],
        )
        writer = CoverLetterWriter(mock_llm_router)
        context = writer._prepare_job_context(job, sample_profile)
        assert "DOMAIN OVERLAP: low" in context
        assert "Do not analogize" in context

    def test_prepare_selection_context_strips_reasons_on_mismatch(
        self, mock_llm_router, sample_profile
    ):
        """Selector alignment reasons are omitted when the JD domain does not overlap."""
        selection = SelectionOutput(
            selected_projects=[
                {
                    "name": "E-commerce Platform",
                    "reason": "Aligns with vendor coordination and work orders",
                },
            ],
            keywords_to_emphasize=["Python"],
            key_achievements=["Reduced API latency by 40%"],
            summary_suggestion="Python engineer",
            raw_response="",
        )
        writer = CoverLetterWriter(mock_llm_router)
        context = writer._prepare_selection_context(
            selection, sample_profile, domain_mismatch=True
        )
        assert "E-commerce Platform" in context
        assert "vendor coordination" not in context
        assert "work orders" not in context

    def test_write_appends_mismatch_rules_on_facilities_jd(
        self, mock_llm_router, sample_profile, sample_selection
    ):
        """First-write system prompt includes mismatch rules for a facilities JD."""
        mock_llm_router.generate.return_value = LLMResponse(
            content=SAMPLE_COVER_LETTER,
            model="qwen2.5:7b",
            provider="ollama",
            tokens_used=400,
            cost=0.0,
        )
        job = JobListing(
            title="Facilities Coordinator",
            company="Property Co",
            job_id="fac-writer-2",
            source=JobSource.MANUAL,
            description=(
                "Coordinate vendors, manage work orders, inspect property, "
                "and oversee HVAC contractors."
            ),
            requirements=[
                JobRequirement(text="Manage work orders and vendor contracts"),
            ],
        )
        writer = CoverLetterWriter(mock_llm_router)
        writer.write(job, sample_profile, sample_selection)
        system = (
            mock_llm_router.generate.call_args_list[0].kwargs["messages"][0].content
        )
        assert _DOMAIN_MISMATCH_RULES in system
        assert "Do not analogize across domains" in system

    def test_fallback_contains_company_and_title(
        self, mock_llm_router, sample_job, sample_profile, sample_selection
    ):
        """Test that fallback letter includes company name and job title."""
        mock_llm_router.generate.side_effect = Exception("LLM error")

        writer = CoverLetterWriter(mock_llm_router)
        result = writer.write(sample_job, sample_profile, sample_selection)

        assert sample_job.company in result.content
        assert sample_job.title in result.content

    def test_write_and_rewrite_share_system_prompt(
        self, mock_llm_router, sample_job, sample_profile, sample_selection
    ):
        """Write and rewrite use the same unified system prompt."""
        mock_llm_router.generate.return_value = LLMResponse(
            content=SAMPLE_COVER_LETTER,
            model="qwen2.5:7b",
            provider="ollama",
            tokens_used=400,
            cost=0.0,
        )

        writer = CoverLetterWriter(mock_llm_router)
        writer.write(sample_job, sample_profile, sample_selection)
        # The writer's own call is the first; the stock-phrase polish may follow.
        write_messages = mock_llm_router.generate.call_args_list[0].kwargs["messages"]
        write_system = write_messages[0].content

        draft = GeneratedCoverLetter(
            content="Draft letter",
            highlighted_experiences=[],
            word_count=2,
            model_used="qwen2.5:7b",
        )
        calls_before = mock_llm_router.generate.call_count
        writer.rewrite(sample_job, sample_profile, sample_selection, draft, "Fix tone")
        # The rewrite's own call comes first; the stock-phrase polish may follow.
        rewrite_messages = mock_llm_router.generate.call_args_list[calls_before].kwargs[
            "messages"
        ]
        rewrite_system = rewrite_messages[0].content

        assert write_system == _COVER_LETTER_SYSTEM + "\n\n" + _MISSION_ABSENT_RULES
        assert rewrite_system == _COVER_LETTER_SYSTEM + "\n\n" + _MISSION_ABSENT_RULES
        assert write_system == rewrite_system
        rewrite_user = rewrite_messages[1].content
        assert "deleting unsupported claims" in rewrite_user
        assert "Do not invent new JD relevance" in rewrite_user

    def test_classic_system_differs_but_shares_grounding(
        self, mock_llm_router, sample_job, sample_profile, sample_selection
    ):
        """Classic style uses a different system prompt with shared grounding."""
        mock_llm_router.generate.return_value = LLMResponse(
            content=SAMPLE_COVER_LETTER,
            model="qwen2.5:7b",
            provider="ollama",
            tokens_used=400,
            cost=0.0,
        )

        writer = CoverLetterWriter(mock_llm_router)
        writer.write(sample_job, sample_profile, sample_selection, style="classic")
        classic_system = (
            mock_llm_router.generate.call_args_list[0].kwargs["messages"][0].content
        )

        assert (
            classic_system
            == _CLASSIC_COVER_LETTER_SYSTEM + "\n\n" + _MISSION_ABSENT_RULES
        )
        assert classic_system != _COVER_LETTER_SYSTEM
        assert _system_prompt_for_style("modern") == (
            _COVER_LETTER_SYSTEM + "\n\n" + _MISSION_ABSENT_RULES
        )
        assert _system_prompt_for_style("classic") == (
            _CLASSIC_COVER_LETTER_SYSTEM + "\n\n" + _MISSION_ABSENT_RULES
        )
        assert _MISSION_PRESENT_RULES in _system_prompt_for_style(
            "modern", has_mission_brief=True
        )
        for marker in _SHARED_GROUNDING_MARKERS:
            assert marker in _COVER_LETTER_SYSTEM
            assert marker in _CLASSIC_COVER_LETTER_SYSTEM

        draft = GeneratedCoverLetter(
            content="Draft letter",
            highlighted_experiences=[],
            word_count=2,
            model_used="qwen2.5:7b",
        )
        calls_before = mock_llm_router.generate.call_count
        writer.rewrite(
            sample_job,
            sample_profile,
            sample_selection,
            draft,
            "Fix tone",
            style="classic",
        )
        rewrite_system = (
            mock_llm_router.generate.call_args_list[calls_before]
            .kwargs["messages"][0]
            .content
        )
        assert rewrite_system == (
            _CLASSIC_COVER_LETTER_SYSTEM + "\n\n" + _MISSION_ABSENT_RULES
        )


class TestGeneratedCoverLetter:
    """Test suite for GeneratedCoverLetter dataclass."""

    def test_dataclass_fields(self):
        """Test GeneratedCoverLetter has required fields."""
        letter = GeneratedCoverLetter(
            content="Test content",
            highlighted_experiences=[],
            word_count=2,
            model_used="test_model",
        )

        assert letter.content == "Test content"
        assert letter.highlighted_experiences == []
        assert letter.word_count == 2
        assert letter.model_used == "test_model"


class TestWriterOutputCleaning:
    """Model output is cleaned before it becomes a letter."""

    def test_invisible_characters_are_removed(
        self, mock_llm_router, sample_job, sample_profile, sample_selection
    ):
        """Zero-width characters and a byte order mark do not reach the letter."""
        mock_llm_router.generate.return_value = LLMResponse(
            content="﻿" + SAMPLE_COVER_LETTER.replace(" ", " ​", 3),
            model="qwen2.5:7b",
            provider="ollama",
            tokens_used=400,
            cost=0.0,
        )
        result = CoverLetterWriter(mock_llm_router).write(
            sample_job, sample_profile, sample_selection
        )
        assert result.content == SAMPLE_WITH_APP_OPENING

    def test_write_polishes_stock_phrase_sentences(
        self, mock_llm_router, sample_job, sample_profile, sample_selection
    ):
        """write() replaces the sentences with stock phrases and counts them."""
        mock_llm_router.generate.side_effect = [
            LLMResponse(
                content=SAMPLE_COVER_LETTER,
                model="qwen2.5:7b",
                provider="ollama",
                tokens_used=400,
                cost=0.0,
            ),
            LLMResponse(
                content=(
                    "1. I am applying for the Senior Python Developer position at "
                    "TechStartup Inc.\n"
                    "2. I reduced API latency by 40% through strategic optimization."
                ),
                model="qwen2.5:7b",
                provider="ollama",
                tokens_used=80,
                cost=0.0,
            ),
        ]
        result = CoverLetterWriter(mock_llm_router).write(
            sample_job, sample_profile, sample_selection
        )
        assert result.stock_phrase_edits == 2
        assert "I am excited to apply" not in result.content
        assert "results-driven" not in result.content
        assert result.content.startswith(f"{APP_OPENING} With five years")
        assert result.word_count == len(result.content.split())


class TestRewritePolish:
    """rewrite() runs the stock-phrase polish on its output, as write() does."""

    @staticmethod
    def _draft() -> GeneratedCoverLetter:
        """
        A draft letter for rewrite().

        Returns:
            The draft.
        """
        return GeneratedCoverLetter(
            content="Draft letter",
            highlighted_experiences=[],
            word_count=2,
            model_used="qwen2.5:7b",
        )

    def test_rewrite_with_a_stock_phrase_is_polished(
        self, mock_llm_router, sample_job, sample_profile, sample_selection
    ):
        """A stock phrase in the rewrite is replaced, and the edit is counted."""
        rewritten = (
            "At Acme I cut API latency by 40%.\n\n"
            "I am confident that my Python work fits this role.\n\n"
            "I would welcome a conversation about the role."
        )
        mock_llm_router.generate.side_effect = [
            LLMResponse(content=rewritten, model="qwen2.5:7b", provider="ollama"),
            LLMResponse(
                content="1. My Python work fits this role.",
                model="qwen2.5:7b",
                provider="ollama",
            ),
        ]
        result = CoverLetterWriter(mock_llm_router).rewrite(
            sample_job, sample_profile, sample_selection, self._draft(), "Fix tone"
        )
        assert "I am confident that" not in result.content
        assert "My Python work fits this role." in result.content
        assert result.stock_phrase_edits == 1
        assert mock_llm_router.generate.call_count == 2
        polish_call = mock_llm_router.generate.call_args_list[1].kwargs
        assert polish_call["task_type"] == TaskType.COVER_LETTER_WRITING
        assert polish_call["temperature"] == 0.2

    def test_rewrite_without_a_stock_phrase_makes_one_call(
        self, mock_llm_router, sample_job, sample_profile, sample_selection
    ):
        """A rewrite with no stock phrase is returned as written."""
        rewritten = "At Acme I cut API latency by 40%.\n\nI would welcome a call."
        mock_llm_router.generate.side_effect = [
            LLMResponse(content=rewritten, model="qwen2.5:7b", provider="ollama"),
        ]
        result = CoverLetterWriter(mock_llm_router).rewrite(
            sample_job, sample_profile, sample_selection, self._draft(), "Fix tone"
        )
        assert result.content == f"{APP_OPENING} {rewritten}"
        assert result.stock_phrase_edits == 0
        assert mock_llm_router.generate.call_count == 1

    def test_rewrite_without_polish_returns_the_raw_rewrite(
        self, mock_llm_router, sample_job, sample_profile, sample_selection
    ):
        """rewrite(polish=False) keeps a stock phrase and makes one call."""
        rewritten = (
            "I am confident that my Python work fits.\n\nI would welcome a call."
        )
        mock_llm_router.generate.side_effect = [
            LLMResponse(content=rewritten, model="qwen2.5:7b", provider="ollama"),
        ]
        result = CoverLetterWriter(mock_llm_router).rewrite(
            sample_job,
            sample_profile,
            sample_selection,
            self._draft(),
            "Fix tone",
            polish=False,
        )
        assert result.content == f"{APP_OPENING} {rewritten}"
        assert result.stock_phrase_edits == 0
        assert mock_llm_router.generate.call_count == 1
