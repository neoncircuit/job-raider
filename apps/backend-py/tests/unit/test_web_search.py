"""
Tavily search provider and web_search entry point (fixtures only).
"""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
import requests

from src.generation.company_mission_search import SearchBlockedError
from src.generation.web_search import (
    TavilyFallbackError,
    last_search_provider,
    reset_tavily_state_for_tests,
    search_tavily,
    web_search,
)
from src.scrapers.company_sites.board_discovery import DiscoveryCap, discover_boards

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "tavily"
FAKE_KEY = "tvly-FAKE-KEY-MUST-NOT-LEAK-99"


@pytest.fixture(autouse=True)
def _reset_tavily() -> None:
    """Reset module-level Tavily fallback state before each test."""
    reset_tavily_state_for_tests()
    yield
    reset_tavily_state_for_tests()


def _tavily_fixture(name: str) -> dict:
    """Load a recorded Tavily JSON fixture."""
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def _mock_post_json(payload: dict, status_code: int = 200) -> MagicMock:
    """Build a mock ``requests.post`` that returns a fixed JSON body."""
    resp = MagicMock()
    resp.status_code = status_code
    resp.json.return_value = payload
    resp.text = json.dumps(payload)
    return MagicMock(return_value=resp)


class TestSearchTavily:
    """``search_tavily`` maps API JSON to result rows."""

    def test_maps_fixture_to_rows(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Fixture results become url, title, snippet rows."""
        monkeypatch.setenv("TAVILY_API_KEY", FAKE_KEY)
        body = _tavily_fixture("success.json")
        post = _mock_post_json(body)
        rows = search_tavily("Acme careers", post=post)
        assert rows[0] == {
            "url": "https://boards.greenhouse.io/acme/jobs/1",
            "title": "Engineer - Acme",
            "snippet": "Join Acme in Singapore.",
        }

    def test_site_suffix_moves_to_include_domains(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Trailing site:host is stripped and sent as include_domains."""
        monkeypatch.setenv("TAVILY_API_KEY", FAKE_KEY)
        post = _mock_post_json(_tavily_fixture("success.json"))
        search_tavily(
            "backend Singapore site:boards.greenhouse.io",
            post=post,
        )
        sent = post.call_args.kwargs["json"]
        assert sent["query"] == "backend Singapore"
        assert sent["include_domains"] == ["boards.greenhouse.io"]
        assert sent["search_depth"] == "basic"

    def test_query_without_site_has_no_include_domains(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Queries without site: are unchanged."""
        monkeypatch.setenv("TAVILY_API_KEY", FAKE_KEY)
        post = _mock_post_json(_tavily_fixture("success.json"))
        search_tavily("company mission about us", post=post)
        sent = post.call_args.kwargs["json"]
        assert sent["query"] == "company mission about us"
        assert "include_domains" not in sent

    def test_key_not_in_error_text(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """HTTP errors must not echo the API key."""
        monkeypatch.setenv("TAVILY_API_KEY", FAKE_KEY)
        resp = MagicMock()
        resp.status_code = 500
        resp.json.side_effect = ValueError("n/a")
        resp.text = f"error with key {FAKE_KEY}"
        post = MagicMock(return_value=resp)
        with pytest.raises(SearchBlockedError) as exc:
            search_tavily("q", post=post)
        assert FAKE_KEY not in str(exc.value)


class TestWebSearch:
    """``web_search`` picks Tavily or DuckDuckGo and handles fallback."""

    def test_no_key_calls_duckduckgo_only(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Without TAVILY_API_KEY, only DuckDuckGo runs."""
        monkeypatch.delenv("TAVILY_API_KEY", raising=False)
        with patch(
            "src.generation.web_search.search_duckduckgo_html",
            return_value=[{"url": "https://x", "title": "t", "snippet": "s"}],
        ) as ddg:
            with patch("src.generation.web_search.search_tavily") as tavily:
                rows = web_search("q")
        assert len(rows) == 1
        ddg.assert_called_once()
        tavily.assert_not_called()
        assert last_search_provider() == "duckduckgo"

    def test_with_key_calls_tavily(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """When a key is set, Tavily answers first."""
        monkeypatch.setenv("TAVILY_API_KEY", FAKE_KEY)
        hit = [{"url": "https://a", "title": "A", "snippet": ""}]
        with patch("src.generation.web_search.search_tavily", return_value=hit) as tav:
            with patch("src.generation.web_search.search_duckduckgo_html") as ddg:
                assert web_search("q") == hit
        tav.assert_called_once()
        ddg.assert_not_called()
        assert last_search_provider() == "tavily"

    @pytest.mark.parametrize("status", [401, 429])
    def test_quota_errors_fallback_and_disable_tavily(
        self, monkeypatch: pytest.MonkeyPatch, status: int
    ) -> None:
        """401/429 use DuckDuckGo and later queries skip Tavily."""
        monkeypatch.setenv("TAVILY_API_KEY", FAKE_KEY)
        ddg_row = [{"url": "https://d", "title": "D", "snippet": ""}]

        def tavily_side_effect(*_a, **_k):
            raise TavilyFallbackError(f"Tavily HTTP {status}")

        with patch(
            "src.generation.web_search.search_tavily",
            side_effect=tavily_side_effect,
        ) as tav:
            with patch(
                "src.generation.web_search.search_duckduckgo_html",
                return_value=ddg_row,
            ) as ddg:
                assert web_search("first") == ddg_row
                assert web_search("second") == ddg_row
        assert tav.call_count == 1
        assert ddg.call_count == 2
        assert last_search_provider() == "duckduckgo"

    def test_tavily_500_raises_blocked_no_ddg(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """A Tavily server error does not fall back to DuckDuckGo."""
        monkeypatch.setenv("TAVILY_API_KEY", FAKE_KEY)
        resp = MagicMock()
        resp.status_code = 500
        resp.json.return_value = {}
        post = MagicMock(return_value=resp)
        with patch("src.generation.web_search.search_duckduckgo_html") as ddg:
            with pytest.raises(SearchBlockedError) as exc:
                web_search("q", post=post)
        assert str(exc.value).startswith("Tavily")
        ddg.assert_not_called()

    def test_tavily_timeout_raises_blocked_no_ddg(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """A Tavily timeout raises SearchBlockedError."""
        monkeypatch.setenv("TAVILY_API_KEY", FAKE_KEY)

        def boom(*_a, **_k):
            raise requests.Timeout("slow")

        with patch("src.generation.web_search.search_duckduckgo_html") as ddg:
            with pytest.raises(SearchBlockedError) as exc:
                web_search("q", post=boom)
        assert str(exc.value).startswith("Tavily")
        ddg.assert_not_called()

    def test_warning_logged_once_on_fallback(
        self, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
    ) -> None:
        """Only one warning is logged when Tavily falls back."""
        monkeypatch.setenv("TAVILY_API_KEY", FAKE_KEY)
        with patch(
            "src.generation.web_search.search_tavily",
            side_effect=TavilyFallbackError("Tavily HTTP 429"),
        ):
            with patch(
                "src.generation.web_search.search_duckduckgo_html",
                return_value=[],
            ):
                web_search("a")
                web_search("b")
        warnings = [r for r in caplog.records if r.levelname == "WARNING"]
        assert len(warnings) == 1
        assert FAKE_KEY not in warnings[0].getMessage()


class TestDiscoveryProvider:
    """Discovery run records name the search provider."""

    def test_discovery_record_provider_tavily(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Default discovery records provider tavily when Tavily answers."""
        monkeypatch.setenv("TAVILY_API_KEY", FAKE_KEY)
        post = _mock_post_json(_tavily_fixture("success.json"))
        with patch("src.generation.web_search.requests.post", post):
            with patch(
                "src.generation.web_search.search_duckduckgo_html",
            ) as ddg:
                result = discover_boards(
                    ["engineer"],
                    cap=DiscoveryCap(max_searches=1, max_results_per_search=3),
                    hosts=["boards.greenhouse.io"],
                )
        assert len(result.searches) == 1
        assert result.searches[0].provider == "tavily"
        ddg.assert_not_called()

    def test_provider_tavily_when_web_search_is_passed_in(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """The scraper passes web_search explicitly; records still say tavily."""
        monkeypatch.setenv("TAVILY_API_KEY", FAKE_KEY)
        post = _mock_post_json(_tavily_fixture("success.json"))
        with patch("src.generation.web_search.requests.post", post):
            result = discover_boards(
                ["engineer"],
                search=web_search,
                cap=DiscoveryCap(max_searches=1),
                hosts=["boards.greenhouse.io"],
            )
        assert result.searches[0].provider == "tavily"

    def test_provider_tavily_on_tavily_error_after_ddg_search(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """A Tavily failure is recorded as tavily, not the previous provider."""
        monkeypatch.delenv("TAVILY_API_KEY", raising=False)
        with patch("src.generation.web_search.search_duckduckgo_html", return_value=[]):
            web_search("warm up on duckduckgo")
        monkeypatch.setenv("TAVILY_API_KEY", FAKE_KEY)
        resp = MagicMock()
        resp.status_code = 500
        with patch(
            "src.generation.web_search.requests.post", MagicMock(return_value=resp)
        ):
            result = discover_boards(
                ["engineer"],
                search=web_search,
                cap=DiscoveryCap(max_searches=1),
                hosts=["boards.greenhouse.io"],
            )
        assert result.error is not None
        assert result.searches[0].provider == "tavily"


class TestTavilyApiContract:
    """Auth and status codes follow the Tavily API reference."""

    def test_key_sent_as_bearer_header_not_body(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """The key goes in the Authorization header only."""
        monkeypatch.setenv("TAVILY_API_KEY", FAKE_KEY)
        post = _mock_post_json(_tavily_fixture("success.json"))
        search_tavily("q", post=post)
        kwargs = post.call_args.kwargs
        assert kwargs["headers"]["Authorization"] == f"Bearer {FAKE_KEY}"
        assert "api_key" not in kwargs["json"]

    @pytest.mark.parametrize("status", [401, 429, 432, 433])
    def test_auth_and_limit_statuses_fall_back(
        self, monkeypatch: pytest.MonkeyPatch, status: int
    ) -> None:
        """Key, rate, plan, and pay-as-you-go limit replies use DuckDuckGo."""
        monkeypatch.setenv("TAVILY_API_KEY", FAKE_KEY)
        resp = MagicMock()
        resp.status_code = status
        with patch(
            "src.generation.web_search.search_duckduckgo_html", return_value=[]
        ) as ddg:
            web_search("q", post=MagicMock(return_value=resp))
        ddg.assert_called_once()
        assert last_search_provider() == "duckduckgo"

    def test_flex_capacity_434_is_blocked_not_fallback(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """434 is a short capacity limit, not a quota; it does not fall back."""
        monkeypatch.setenv("TAVILY_API_KEY", FAKE_KEY)
        resp = MagicMock()
        resp.status_code = 434
        with patch("src.generation.web_search.search_duckduckgo_html") as ddg:
            with pytest.raises(SearchBlockedError):
                web_search("q", post=MagicMock(return_value=resp))
        ddg.assert_not_called()
