"""
Unified web search for board discovery, Find company site, and mission search.

Tavily is the primary provider when ``TAVILY_API_KEY`` is set. DuckDuckGo is
the backup when the key is missing or Tavily returns auth or quota errors.
"""

from __future__ import annotations

import json
import logging
import os
import re
import threading
from typing import Any, Callable

import requests

from .company_mission_search import (
    MAX_SEARCH_RESULTS,
    SEARCH_TIMEOUT_S,
    SearchBlockedError,
    search_duckduckgo_html,
)

logger = logging.getLogger(__name__)

TAVILY_SEARCH_URL = "https://api.tavily.com/search"
# Key (401, 403), rate (429), plan (432) and pay-as-you-go (433) limits.
# 434 (flex tier capacity) is short-lived, so it does not fall back.
_TAVILY_FALLBACK_STATUS = frozenset({401, 403, 429, 432, 433})
_SITE_SUFFIX = re.compile(r"\s+site:([\w.-]+)\s*$", re.IGNORECASE)

_tavily_lock = threading.Lock()
_tavily_failed_for_process = False
_tavily_warned = False
# Per thread, so parallel keyword searches do not read each other.
_provider_state = threading.local()


class TavilyFallbackError(Exception):
    """Auth or plan and rate limit errors; ``web_search`` falls back to DuckDuckGo."""


def reset_tavily_state_for_tests() -> None:
    """Reset Tavily fallback flags and last provider (test helper)."""
    global _tavily_failed_for_process, _tavily_warned
    with _tavily_lock:
        _tavily_failed_for_process = False
        _tavily_warned = False
    _set_last_provider("duckduckgo")


def last_search_provider() -> str:
    """
    Return the provider of the last ``web_search`` call in this thread.

    The value is set before each attempt, so a failed search reports the
    provider that failed.

    Returns:
        ``tavily`` or ``duckduckgo``.
    """
    return str(getattr(_provider_state, "name", "duckduckgo"))


def _set_last_provider(name: str) -> None:
    """
    Record the provider of the current search attempt for this thread.

    Args:
        name: ``tavily`` or ``duckduckgo``.
    """
    _provider_state.name = name


def _mark_tavily_failed() -> None:
    global _tavily_failed_for_process, _tavily_warned
    with _tavily_lock:
        _tavily_failed_for_process = True
        if not _tavily_warned:
            _tavily_warned = True
            logger.warning(
                "Tavily search unavailable; using DuckDuckGo until process restart"
            )


def _tavily_disabled() -> bool:
    with _tavily_lock:
        return _tavily_failed_for_process


def _split_site_suffix(query: str) -> tuple[str, str | None]:
    """
    Remove a trailing ``site:<host>`` from a query.

    Args:
        query: Full search query.

    Returns:
        Tuple of trimmed query and optional host for ``include_domains``.
    """
    match = _SITE_SUFFIX.search(query)
    if not match:
        return query.strip(), None
    host = match.group(1)
    trimmed = query[: match.start()].strip()
    return trimmed, host


def _parse_tavily_results(data: Any, max_results: int) -> list[dict[str, str]]:
    """
    Map Tavily JSON ``results`` to unified search rows.

    Args:
        data: Parsed JSON body.
        max_results: Maximum rows to return.

    Returns:
        List of dicts with ``url``, ``title``, and ``snippet``.

    Raises:
        SearchBlockedError: When the body shape is invalid.
    """
    if not isinstance(data, dict):
        raise SearchBlockedError("Tavily response was not a JSON object")
    raw = data.get("results")
    if not isinstance(raw, list):
        raise SearchBlockedError("Tavily response missing results list")
    rows: list[dict[str, str]] = []
    for item in raw:
        if not isinstance(item, dict):
            continue
        url = item.get("url")
        if not isinstance(url, str) or not url:
            continue
        title = item.get("title")
        content = item.get("content")
        rows.append(
            {
                "url": url,
                "title": title if isinstance(title, str) else "",
                "snippet": content if isinstance(content, str) else "",
            }
        )
        if len(rows) >= max_results:
            break
    return rows


def _sanitize_exc_message(message: str, secret: str) -> str:
    if secret and secret in message:
        return message.replace(secret, "***")
    return message


def search_tavily(
    query: str,
    max_results: int = MAX_SEARCH_RESULTS,
    timeout_s: float = SEARCH_TIMEOUT_S,
    *,
    post: Callable[..., requests.Response] | None = None,
) -> list[dict[str, str]]:
    """
    Call the Tavily Search API and return unified result rows.

    Args:
        query: Search query; a trailing ``site:<host>`` moves to ``include_domains``.
        max_results: Maximum result rows.
        timeout_s: HTTP timeout in seconds.
        post: Injectable ``requests.post`` for tests.

    Returns:
        List of dicts with ``url``, ``title``, and ``snippet``.

    Raises:
        ValueError: When ``TAVILY_API_KEY`` is not set.
        TavilyFallbackError: On auth or quota HTTP statuses.
        SearchBlockedError: On other HTTP, timeout, or bad JSON failures.
    """
    api_key = os.environ.get("TAVILY_API_KEY", "").strip()
    if not api_key:
        raise ValueError("TAVILY_API_KEY is not set")

    trimmed, domain = _split_site_suffix(query)
    body: dict[str, Any] = {
        "query": trimmed,
        "search_depth": "basic",
        "max_results": max_results,
    }
    if domain:
        body["include_domains"] = [domain]

    post_fn = post or requests.post
    try:
        resp = post_fn(
            TAVILY_SEARCH_URL,
            json=body,
            headers={"Authorization": f"Bearer {api_key}"},
            timeout=timeout_s,
        )
    except requests.Timeout as exc:
        raise SearchBlockedError(f"Tavily search timed out after {timeout_s}s") from exc
    except requests.RequestException as exc:
        msg = _sanitize_exc_message(str(exc), api_key)
        raise SearchBlockedError(f"Tavily search request failed: {msg}") from exc

    if resp.status_code in _TAVILY_FALLBACK_STATUS:
        raise TavilyFallbackError(f"Tavily HTTP {resp.status_code}")

    if resp.status_code >= 500:
        raise SearchBlockedError(f"Tavily server error HTTP {resp.status_code}")

    if resp.status_code != 200:
        raise SearchBlockedError(f"Tavily HTTP {resp.status_code}")

    try:
        data = resp.json()
    except json.JSONDecodeError as exc:
        raise SearchBlockedError("Tavily returned invalid JSON") from exc

    return _parse_tavily_results(data, max_results)


def web_search(
    query: str,
    max_results: int = MAX_SEARCH_RESULTS,
    timeout_s: float = SEARCH_TIMEOUT_S,
    *,
    post: Callable[..., requests.Response] | None = None,
) -> list[dict[str, str]]:
    """
    Run web search with Tavily when configured, else DuckDuckGo.

    When Tavily returns auth or quota errors, DuckDuckGo is used for the rest
    of the process. Other Tavily failures raise ``SearchBlockedError``.

    Args:
        query: Search query.
        max_results: Maximum result rows.
        timeout_s: HTTP timeout in seconds.
        post: Injectable ``requests.post`` for Tavily (tests only).

    Returns:
        List of dicts with ``url``, ``title``, and ``snippet``.

    Raises:
        SearchBlockedError: When Tavily fails without fallback or DuckDuckGo blocks.
    """
    key = os.environ.get("TAVILY_API_KEY", "").strip()
    use_tavily = bool(key) and not _tavily_disabled()

    if use_tavily:
        _set_last_provider("tavily")
        try:
            return search_tavily(
                query,
                max_results=max_results,
                timeout_s=timeout_s,
                post=post,
            )
        except TavilyFallbackError:
            _mark_tavily_failed()

    _set_last_provider("duckduckgo")
    return search_duckduckgo_html(query, max_results=max_results, timeout_s=timeout_s)
