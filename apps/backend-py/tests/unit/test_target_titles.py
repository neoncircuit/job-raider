"""
Target job-title suggestion: rules, LLM stub, fallback, upload hook, endpoint.
"""

from __future__ import annotations

import json
from datetime import datetime
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from src.extractors.resume_parser import ResumeParser
from src.extractors.target_titles import (
    COMMON_JOB_TITLES,
    SKILL_TITLE_RULES,
    TargetSuggestion,
    fallback_titles_from_profile,
    filter_job_titles,
    suggest_target_titles,
)
from src.models.user_profile import (
    ContactInfo,
    Education,
    Skill,
    SkillCategory,
    TargetJob,
    UserProfile,
)


def _graduate_profile() -> UserProfile:
    """Made-up profile for tests (no real CV text)."""
    return UserProfile(
        name="Alex Example",
        contact=ContactInfo(email="alex@example.com", location="Singapore"),
        summary="Builds APIs and ML demos.",
        skills=[
            Skill(name="Python", category=SkillCategory.PROGRAMMING_LANGUAGE),
            Skill(name="FastAPI", category=SkillCategory.FRAMEWORK),
            Skill(name="PyTorch", category=SkillCategory.TOOL),
        ],
        education=[
            Education(
                degree="Bachelor of Science in Computer Science",
                school="Example University",
            )
        ],
        targets=TargetJob(
            keywords=[],
            locations=["Singapore"],
            experience_levels=[],
            remote_preference=False,
            industries=[],
        ),
    )


class TestTitleRule:
    """Title filter keeps job titles and drops topics and seniority."""

    def test_keeps_valid_titles(self) -> None:
        raw = [
            "Software Engineer",
            "AI Engineer",
            "Data Analyst",
            "computer science",
            "AI Systems",
            "Agent Memory Pipelines",
            "Senior Software Engineer",
        ]
        assert filter_job_titles(raw) == [
            "Software Engineer",
            "AI Engineer",
            "Data Analyst",
        ]

    def test_drops_niche_titles_not_on_the_common_list(self) -> None:
        """Topic words with a role noun added are not common posting titles."""
        raw = [
            "AI Reliability Engineer",
            "Agent Memory Pipeline Developer",
            "Model Evaluation Specialist",
            "AI Systems Engineer",
            "Backend Developer",
        ]
        assert filter_job_titles(raw) == ["Backend Developer"]

    def test_uses_the_list_spelling(self) -> None:
        """A case variant is kept with the common list spelling."""
        assert filter_job_titles(["machine learning engineer"]) == [
            "Machine Learning Engineer"
        ]

    def test_every_fallback_title_is_on_the_list(self) -> None:
        """The skills fallback only gives titles from the common list."""
        for _terms, titles in SKILL_TITLE_RULES:
            for title in titles:
                assert title in COMMON_JOB_TITLES

    def test_prompt_and_schema_list_the_common_titles(self) -> None:
        """The model is asked to pick from the list, and the schema says so."""
        router = _mock_router(json.dumps({"titles": ["Software Engineer"]}))
        suggest_target_titles(_graduate_profile(), router)
        kwargs = router.generate.call_args.kwargs
        system = kwargs["messages"][0].content
        assert "Data Engineer" in system
        items = kwargs["response_schema"]["properties"]["titles"]["items"]
        assert set(items["enum"]) == set(COMMON_JOB_TITLES)
        assert kwargs["temperature"] == 0

    def test_dedupes_and_caps(self) -> None:
        raw = ["Software Engineer", "software engineer", "Backend Engineer"] + [
            "AI Engineer"
        ] * 10
        result = filter_job_titles(raw)
        assert len(result) <= 8
        assert len([t for t in result if t.casefold() == "software engineer"]) == 1


def _mock_router(content: str) -> MagicMock:
    router = MagicMock()
    router.generate.return_value = SimpleNamespace(
        content=content,
        model="test-model",
    )
    return router


class TestSuggestTargetTitles:
    """LLM and fallback paths."""

    def test_llm_good_titles(self) -> None:
        payload = json.dumps(
            {
                "titles": [
                    "Software Engineer",
                    "Backend Engineer",
                    "AI Engineer",
                    "Data Engineer",
                ]
            }
        )
        result = suggest_target_titles(_graduate_profile(), _mock_router(payload))
        assert result.source == "llm"
        assert "Software Engineer" in result.titles

    def test_llm_topics_only_uses_fallback(self) -> None:
        payload = json.dumps(
            {
                "titles": [
                    "Computer Science",
                    "AI Systems",
                    "Agent Memory Pipelines",
                ]
            }
        )
        result = suggest_target_titles(_graduate_profile(), _mock_router(payload))
        assert result.source == "fallback"
        assert "Software Engineer" in result.titles

    def test_llm_error_uses_fallback(self) -> None:
        router = MagicMock()
        router.generate.side_effect = RuntimeError("offline")
        result = suggest_target_titles(_graduate_profile(), router)
        assert result.source == "fallback"
        assert len(result.titles) >= 1

    def test_bad_json_uses_fallback(self) -> None:
        result = suggest_target_titles(
            _graduate_profile(), _mock_router("not json at all")
        )
        assert result.source == "fallback"


class TestResumeParserKeywords:
    """Upload path assigns keywords from suggestion."""

    def test_parse_text_sets_keywords_from_suggestion(self) -> None:
        router = MagicMock()
        parser = ResumeParser(llm_router=router)
        titles = ["Software Engineer", "Backend Engineer"]
        with patch(
            "src.extractors.resume_parser.suggest_target_titles",
            return_value=TargetSuggestion(titles=titles, source="llm"),
        ):
            profile = parser.parse_text("skills: python")
        assert profile.targets is not None
        assert profile.targets.keywords == titles


@pytest.fixture
def profile_client():
    """Client with an active in-memory profile."""
    profile = _graduate_profile()
    stored = {
        "prof_1": {
            "profile": profile,
            "resume_path": None,
            "created_at": datetime.now(),
            "updated_at": datetime.now(),
        }
    }
    with patch("src.api.routes.profile.stored_profiles", stored, create=True), patch(
        "src.api.routes.profile.active_profile_id", "prof_1", create=True
    ), patch("src.api.routes.profile._persist_state", lambda: None), patch(
        "src.api.routes.profile.suggest_target_titles",
        return_value=TargetSuggestion(
            titles=["Software Engineer", "AI Engineer"], source="llm"
        ),
    ):
        from src.api.auth import verify_api_key
        from src.api.main import app

        app.dependency_overrides[verify_api_key] = lambda: None
        tc = TestClient(app, raise_server_exceptions=False)
        yield tc, stored
        app.dependency_overrides.clear()


class TestSuggestTargetsEndpoint:
    """POST /api/profile/suggest-targets."""

    def test_returns_suggestions_without_changing_profile(self, profile_client) -> None:
        client, stored = profile_client
        before = list(stored["prof_1"]["profile"].targets.keywords)
        resp = client.post("/api/profile/suggest-targets")
        assert resp.status_code == 200
        body = resp.json()
        assert body["source"] == "llm"
        assert "Software Engineer" in body["suggestions"]
        assert stored["prof_1"]["profile"].targets.keywords == before

    def test_404_without_active_profile(self) -> None:
        with patch("src.api.routes.profile.active_profile_id", None, create=True):
            from src.api.auth import verify_api_key
            from src.api.main import app

            app.dependency_overrides[verify_api_key] = lambda: None
            client = TestClient(app, raise_server_exceptions=False)
            resp = client.post("/api/profile/suggest-targets")
            app.dependency_overrides.clear()
        assert resp.status_code == 404


class TestFallbackWholeWords:
    """The skills fallback matches whole words, not parts of words."""

    @staticmethod
    def _titles_for(skills: list[str]) -> list[str]:
        """Fallback titles for a made-up skills list."""
        profile = UserProfile.model_construct(
            education=[], skills=[Skill(name=name) for name in skills]
        )
        return filter_job_titles(fallback_titles_from_profile(profile))

    def test_rag_inside_a_word_does_not_add_ai_titles(self) -> None:
        """'Cloud Storage' and 'Drag and drop UI' are not RAG."""
        assert "AI Engineer" not in self._titles_for(["Cloud Storage"])
        assert "AI Engineer" not in self._titles_for(["Drag and drop UI"])

    def test_whole_word_skills_still_match(self) -> None:
        """RAG, SQL databases and Node.js still map to their titles."""
        assert "AI Engineer" in self._titles_for(["RAG"])
        assert "Data Analyst" in self._titles_for(["PostgreSQL"])
        assert "Backend Engineer" in self._titles_for(["Node.js"])
