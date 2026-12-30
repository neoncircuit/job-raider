"""
Job Raider - Company Site Finder

Finds a job's posting or careers page on the company's own site or on a
known applicant tracking system (ATS). Search and fetch are injected, so
tests need no network. A link is returned only when the fetched page names
the company, and an exact posting also matches the job title. A wrong link
is worse than no link, so the finder returns level ``none`` when unsure.

Author: Job Raider
Date: 2026-11-20
"""

from __future__ import annotations

import logging
import re
import unicodedata
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional, Sequence, Set, Tuple
from urllib.parse import urlparse

import requests

from ..generation.company_mission_search import SearchBlockedError, fetch_page
from ..generation.web_search import web_search

logger = logging.getLogger(__name__)

MAX_RESULTS = 8
MAX_FETCH = 5
TITLE_MATCH_RATIO = 0.8

LEVEL_EXACT = "exact"
LEVEL_CAREERS = "careers"
LEVEL_NONE = "none"

_LEGAL_SUFFIXES: Set[str] = {
    "pte",
    "ltd",
    "limited",
    "llp",
    "llc",
    "inc",
    "co",
    "corp",
    "corporation",
    "plc",
    "pvt",
    "private",
}
_TITLE_STOPWORDS: Set[str] = {"a", "an", "and", "at", "for", "in", "of", "the", "to"}
_PORTAL_LABELS: Set[str] = {
    "mycareersfuture",
    "linkedin",
    "indeed",
    "jobstreet",
    "glassdoor",
    "jobsdb",
    "monster",
    "ziprecruiter",
    "seek",
    "adzuna",
    "jora",
    "careerjet",
}
_ATS_SUFFIXES: Tuple[str, ...] = (
    "greenhouse.io",
    "lever.co",
    "myworkdayjobs.com",
    "smartrecruiters.com",
    "ashbyhq.com",
    "workable.com",
    "successfactors.com",
    "successfactors.eu",
    "taleo.net",
    "icims.com",
    "bamboohr.com",
    "recruitee.com",
    "personio.com",
    "personio.de",
    "jobvite.com",
    "breezy.hr",
    "teamtailor.com",
)
_CAREERS_MARKER = re.compile(r"career|jobs|join|vacanc|opening|hiring")
_SENIORITY_WORDS: Set[str] = {
    "senior",
    "sr",
    "lead",
    "principal",
    "staff",
    "manager",
    "director",
    "head",
}

SearchFn = Callable[[str], List[Dict[str, str]]]
FetchFn = Callable[[str], Tuple[str, str]]


@dataclass
class CompanySiteResult:
    """
    Outcome of looking for a job on the company's own site.

    Attributes:
        level: ``exact`` (posting), ``careers`` (careers page), or ``none``.
        url: Verified page URL, or None when level is ``none``.
        page_title: Title of the verified page.
        evidence: Human-readable checks that the page passed.
        checked_at: UTC time of the check, ISO 8601.
        query: Search query that was used.
        search_failed: True when the search itself failed (for example a
            network error), so the outcome is not a real answer and is not cached.
        pages_attempted: Number of candidate pages that were fetched.
        pages_loaded: Number of those pages that loaded (returned content).
        in_singapore: True when the page host or the page itself says Singapore.
    """

    level: str
    url: Optional[str] = None
    page_title: Optional[str] = None
    evidence: List[str] = field(default_factory=list)
    checked_at: str = ""
    query: str = ""
    search_failed: bool = False
    pages_attempted: int = 0
    pages_loaded: int = 0
    in_singapore: bool = False

    def to_dict(self) -> Dict[str, Any]:
        """
        Serialize the result for the API and the cache.

        Returns:
            Plain dict with JSON-ready values.
        """
        return asdict(self)


def _words(text: str) -> List[str]:
    """
    Split text into lowercase alphanumeric words.

    Letters with accents become plain letters, so "Crédit" stays one word.

    Args:
        text: Any text.

    Returns:
        The words in order.
    """
    decomposed = unicodedata.normalize("NFKD", text or "")
    plain = "".join(char for char in decomposed if not unicodedata.combining(char))
    return re.findall(r"[a-z0-9]+", plain.lower())


def clean_company_name(name: str) -> str:
    """
    Normalize a company name and drop trailing legal suffixes.

    Args:
        name: Company name as listed on the job, e.g. "Acme Pte. Ltd.".

    Returns:
        Lowercase words joined by one space; empty when nothing is left.
    """
    words = _words(name)
    while words and words[-1] in _LEGAL_SUFFIXES:
        words.pop()
    return " ".join(words)


def _host(url: str) -> str:
    """
    Return the lowercase host of a URL.

    Args:
        url: Absolute URL.

    Returns:
        The host, or an empty string when there is none.
    """
    return (urlparse(url).hostname or "").lower()


def is_portal_url(url: str) -> bool:
    """
    Tell whether a URL belongs to a job portal or aggregator.

    Args:
        url: Absolute URL.

    Returns:
        True for known job portals, False otherwise.
    """
    host = _host(url)
    if host == "careers.gov.sg" or host.endswith(".careers.gov.sg"):
        return True
    return any(label in _PORTAL_LABELS for label in host.split("."))


def is_ats_url(url: str) -> bool:
    """
    Tell whether a URL is on a known applicant tracking system.

    Args:
        url: Absolute URL.

    Returns:
        True when the host is an ATS host or one of its subdomains.
    """
    host = _host(url)
    return any(host == s or host.endswith("." + s) for s in _ATS_SUFFIXES)


def is_singapore_host(url: str) -> bool:
    """
    Tell whether a URL is on a Singapore domain.

    Args:
        url: Absolute URL.

    Returns:
        True when the host ends in ``.sg``.
    """
    return _host(url).endswith(".sg")


def is_official_url(url: str, company: str) -> bool:
    """
    Tell whether a URL is on the company's own domain or on a known ATS.

    Args:
        url: Absolute URL.
        company: Company name from the job listing.

    Returns:
        True for an ATS host or a host with the full company name, unless the
        host is a job portal.
    """
    if is_portal_url(url):
        return False
    return is_ats_url(url) or _is_full_name_domain(url, clean_company_name(company))


_ACRONYM_STOPWORDS: Set[str] = {"of", "and", "the"}
_BRAND_PREFIXES: Tuple[str, ...] = (
    "lifeat",
    "join",
    "careersat",
    "workat",
    "jobsat",
)
_MULTI_SUFFIXES: Set[str] = {
    "ac.uk",
    "co.jp",
    "co.nz",
    "co.uk",
    "com.au",
    "com.br",
    "com.hk",
    "com.my",
    "com.sg",
    "edu.au",
    "edu.my",
    "edu.sg",
    "gov.sg",
    "net.sg",
    "org.sg",
    "org.uk",
}


def _main_host_label(url: str) -> str:
    """
    Return the host label just before the public suffix.

    For ``careers.nit.edu.sg`` the label is ``nit``. For
    ``jobs.harbourline.com.sg`` it is ``harbourline``. For
    ``singapore.jobboard.example`` it is ``jobboard``, not the city
    subdomain.

    Args:
        url: Absolute URL.

    Returns:
        The main label with punctuation removed, or an empty string.
    """
    host = _host(url)
    if host.startswith("www."):
        host = host[4:]
    parts = host.split(".")
    if not parts:
        return ""
    if len(parts) >= 3 and ".".join(parts[-2:]) in _MULTI_SUFFIXES:
        raw = parts[-3]
    elif len(parts) >= 2:
        raw = parts[-2]
    else:
        raw = parts[0]
    return re.sub(r"[^a-z0-9]", "", raw)


def _host_labels(url: str) -> List[str]:
    """
    Return the alphanumeric labels of a URL host.

    Args:
        url: Absolute URL.

    Returns:
        Labels in order, without a leading www, with punctuation removed.
    """
    host = _host(url)
    if host.startswith("www."):
        host = host[4:]
    labels: List[str] = []
    for part in host.split("."):
        cleaned = re.sub(r"[^a-z0-9]", "", part)
        if cleaned and cleaned != "www":
            labels.append(cleaned)
    return labels


def _company_acronyms(name_words: Sequence[str]) -> Set[str]:
    """
    Build the initials of the company words.

    The words of, and, and the are left out. Letters inside a word are not
    used.

    Args:
        name_words: Cleaned company words, in order.

    Returns:
        The initials when they are at least three letters, otherwise an empty set.
    """
    significant = [word for word in name_words if word not in _ACRONYM_STOPWORDS]
    if len(significant) < 2:
        return set()
    initials = "".join(word[0] for word in significant)
    if len(initials) < 3:
        return set()
    return {initials}


def _is_full_name_domain(url: str, name: str) -> bool:
    """
    Tell whether a host label is the company name with spaces removed.

    Args:
        url: Absolute URL.
        name: Cleaned company name.

    Returns:
        True when a host label equals that name.
    """
    slug = "".join(_words(name))
    if not slug:
        return False
    return any(label == slug for label in _host_labels(url))


def _is_narrow_company_domain(url: str, name: str) -> bool:
    """
    Tell whether a host label is an acronym, a first word, or a hiring brand.

    A first word must have at least four letters, and the main label must
    equal that word. A brand label is one fixed hiring prefix plus that word,
    for example ``lifeatlumen``. Only the main label is checked, not a
    subdomain or the public suffix.

    Args:
        url: Absolute URL.
        name: Cleaned company name.

    Returns:
        True when the main host label is one of those three forms.
    """
    words = _words(name)
    if not words:
        return False
    allowed = set(_company_acronyms(words))
    first = words[0]
    if len(first) >= 4:
        allowed.add(first)
        allowed.update(prefix + first for prefix in _BRAND_PREFIXES)
    if not allowed:
        return False
    main = _main_host_label(url)
    return bool(main) and main in allowed


def _title_names_company(name: str, page_title: str) -> bool:
    """
    Tell whether a page title names every word of the company.

    Args:
        name: Cleaned company name.
        page_title: Title of the fetched page.

    Returns:
        True when every company word appears in the title.
    """
    name_words = _words(name)
    if not name_words:
        return False
    return set(name_words) <= set(_words(page_title))


def _title_matches(job_title: str, page_title: str) -> bool:
    """
    Tell whether a page title names the job, in any word order.

    At least 80 % of the job title words must appear, and at least two
    words when the job title has two or more. A page title that adds a
    seniority word (senior, lead, manager, and so on) that the job title does
    not have is rejected.

    Args:
        job_title: Job title as listed.
        page_title: Title of the fetched page.

    Returns:
        True when the page title matches the job title.
    """
    job_words = [w for w in _words(job_title) if w not in _TITLE_STOPWORDS]
    if not job_words:
        return False
    page_words = set(_words(page_title))
    extra_seniority = (page_words - set(_words(job_title))) & _SENIORITY_WORDS
    if extra_seniority:
        return False
    matched = sum(1 for w in job_words if w in page_words)
    needed = min(2, len(job_words))
    return matched >= needed and matched / len(job_words) >= TITLE_MATCH_RATIO


def _names_company_in_title_or_url(name: str, url: str, page_title: str) -> bool:
    """
    Tell whether an ATS page names the company in its title or its URL.

    The page text is not enough: a posting of another company can mention our
    company as a client. All words of the company name must be in the page
    title, or the first k words of the company name, joined, must equal a
    whole word of the URL, for some k (for example ``harbourline`` in
    ``harbourline.wd3.myworkdayjobs.com``, or ``lumenanalytics`` in
    ``boards.greenhouse.io/lumenanalytics``). A single first word must have at
    least four letters.

    Args:
        name: Cleaned company name (lowercase words).
        url: Page URL.
        page_title: Title of the fetched page.

    Returns:
        True when the company is named in the title or the URL.
    """
    name_words = _words(name)
    if not name_words:
        return False
    if set(name_words) <= set(_words(page_title)):
        return True
    url_words = set(_words(url))
    for k in range(1, len(name_words) + 1):
        joined = "".join(name_words[:k])
        if len(joined) >= 4 and joined in url_words:
            return True
    return False


def _careers_marker(url: str, page_title: str) -> bool:
    """
    Tell whether a URL path or page title says it is a careers page.

    Args:
        url: Page URL.
        page_title: Title of the fetched page.

    Returns:
        True when "career", "jobs", or a similar word appears.
    """
    path = urlparse(url).path.lower()
    return bool(
        _CAREERS_MARKER.search(path) or _CAREERS_MARKER.search(page_title.lower())
    )


def find_company_site(
    company: str,
    job_title: str,
    *,
    search: SearchFn = web_search,
    fetch: FetchFn = fetch_page,
    max_results: int = MAX_RESULTS,
    max_fetch: int = MAX_FETCH,
) -> CompanySiteResult:
    """
    Find the job's posting or careers page on the company's own site or ATS.

    Portal URLs are skipped before any fetch. A URL is fetched when its host
    is an ATS host, or when a host label is the full company name. It is also
    fetched when a label is the company initials, the first company word, or
    a fixed hiring prefix plus that word. Those three also need a page title
    that names every company word. A fetched page must name every word of the
    company. An exact posting also needs a matching page title. A careers page
    needs a company domain and a careers word in the URL or title. An exact
    posting always beats a careers page. A page on an unknown domain is not
    fetched. A result with no link lists each search host and why it was skipped.

    Search uses two queries. Query 1 is the company name, the job title, and
    the word careers. Query 2 is the company name and careers only. Query 2
    runs only when query 1 does not find an exact posting. Each query may
    fetch up to ``max_fetch`` pages. A URL from query 2 that already appeared
    in query 1 is skipped. An exact link from either query beats a careers
    page. A careers link from query 1 beats a careers link from query 2.
    When query 2 fails with a network or blocked-search error, the query 1
    result is kept and the evidence notes ``second search failed``.

    Args:
        company: Company name from the job listing.
        job_title: Job title from the job listing.
        search: Function that takes a query and returns result dicts with a
            ``url`` key.
        fetch: Function that takes a URL and returns ``(title, text)``; both
            empty means the fetch failed.
        max_results: Maximum search results to consider.
        max_fetch: Maximum pages to fetch for each search query.

    Returns:
        ``CompanySiteResult`` with level, URL, evidence, and time checked.
    """
    checked_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    name = clean_company_name(company)
    query = f"{name} {job_title} careers".strip()
    second_query = f"{name} careers".strip()
    attempted = 0
    attempted_q1 = 0
    attempted_q2 = 0
    loaded = 0

    def _none(
        evidence: List[str],
        search_failed: bool = False,
        result_query: Optional[str] = None,
    ) -> CompanySiteResult:
        return CompanySiteResult(
            level=LEVEL_NONE,
            evidence=evidence,
            checked_at=checked_at,
            query=result_query if result_query is not None else query,
            search_failed=search_failed,
            pages_attempted=attempted,
            pages_loaded=loaded,
        )

    if not name:
        return _none(["company name is empty"])

    try:
        hits_q1: Sequence[Dict[str, str]] = search(query)[:max_results]
    except requests.RequestException as exc:
        return _none([f"search failed: {exc}"], search_failed=True)

    first_query_urls = {hit.get("url", "") for hit in hits_q1 if hit.get("url")}
    combined_query = f"{query} | {second_query}"

    name_words = set(_words(name))
    careers_q1: Optional[CompanySiteResult] = None
    careers_q2: Optional[CompanySiteResult] = None
    skipped: List[str] = []

    def _skip(url: str, reason: str) -> None:
        """
        Record one skipped search result by host and reason.

        Args:
            url: Search result URL. May be empty.
            reason: Why the result was not used.

        Returns:
            None. The line is appended to ``skipped``.
        """
        host = _host(url) or "(missing host)"
        skipped.append(f"{host}: {reason}")

    def _process_hits(
        hits: Sequence[Dict[str, str]],
        active_query: str,
        *,
        skip_duplicates: bool,
    ) -> Optional[CompanySiteResult]:
        """
        Walk search hits with the same verification rules as query 1.

        Args:
            hits: Search result dicts with a ``url`` key.
            active_query: Query string stored on a returned result.
            skip_duplicates: When true, skip URLs that appeared in query 1.

        Returns:
            An exact-match result, or None when no exact posting was found.
        """
        nonlocal attempted, attempted_q1, attempted_q2, loaded, careers_q1, careers_q2
        is_first_query = active_query == query
        for hit in hits:
            url = hit.get("url", "")
            if skip_duplicates and url and url in first_query_urls:
                _skip(url, "already seen in first search")
                continue
            if not url:
                _skip(url, "not an ATS or company domain")
                continue
            if is_portal_url(url):
                _skip(url, "portal")
                continue
            ats = is_ats_url(url)
            full_name = _is_full_name_domain(url, name)
            narrow = (
                (not ats) and (not full_name) and _is_narrow_company_domain(url, name)
            )
            own_domain = full_name or narrow
            if not ats and not own_domain:
                _skip(url, "not an ATS or company domain")
                continue
            query_attempted = attempted_q1 if is_first_query else attempted_q2
            if query_attempted >= max_fetch:
                _skip(url, "fetch limit")
                continue
            if is_first_query:
                attempted_q1 += 1
            else:
                attempted_q2 += 1
            attempted += 1
            try:
                page_title, text = fetch(url)
            except Exception:
                logger.warning(
                    "company site fetch failed for host %s",
                    _host(url) or "(missing host)",
                )
                _skip(url, "fetch failed")
                continue
            if not page_title and not text:
                _skip(url, "fetch failed")
                continue
            loaded += 1
            if narrow and not _title_names_company(name, page_title):
                _skip(url, "company not named in the page title")
                continue
            if not name_words <= set(_words(f"{page_title} {text}")):
                _skip(url, "company not named")
                continue
            if ats and not _names_company_in_title_or_url(name, url, page_title):
                _skip(url, "company not named")
                continue

            in_singapore = is_singapore_host(url) or "singapore" in _words(
                f"{page_title} {text}"
            )
            host_note = f"host {_host(url)} is an ATS" if ats else "company domain"
            if _title_matches(job_title, page_title):
                return CompanySiteResult(
                    level=LEVEL_EXACT,
                    url=url,
                    page_title=page_title,
                    evidence=[
                        host_note,
                        "page names the company",
                        "page title matches the job title",
                    ],
                    checked_at=checked_at,
                    query=active_query,
                    pages_attempted=attempted,
                    pages_loaded=loaded,
                    in_singapore=in_singapore,
                )
            careers_slot = careers_q1 if active_query == query else careers_q2
            if own_domain and careers_slot is None and _careers_marker(url, page_title):
                candidate = CompanySiteResult(
                    level=LEVEL_CAREERS,
                    url=url,
                    page_title=page_title,
                    evidence=[host_note, "page names the company", "careers page"],
                    checked_at=checked_at,
                    query=active_query,
                    pages_attempted=attempted,
                    pages_loaded=loaded,
                    in_singapore=in_singapore,
                )
                if active_query == query:
                    careers_q1 = candidate
                else:
                    careers_q2 = candidate
                continue
            _skip(url, "title does not match")
        return None

    exact = _process_hits(hits_q1, query, skip_duplicates=False)
    if exact is not None:
        return exact

    second_search_failed = False
    try:
        hits_q2: Sequence[Dict[str, str]] = search(second_query)[:max_results]
    except (requests.RequestException, SearchBlockedError):
        second_search_failed = True
        hits_q2 = []

    if not second_search_failed:
        exact = _process_hits(hits_q2, second_query, skip_duplicates=True)
        if exact is not None:
            return exact

    if careers_q1 is not None:
        if second_search_failed:
            careers_q1.evidence.append("second search failed")
        careers_q1.pages_attempted = attempted
        careers_q1.pages_loaded = loaded
        return careers_q1

    if careers_q2 is not None:
        careers_q2.pages_attempted = attempted
        careers_q2.pages_loaded = loaded
        return careers_q2

    evidence = list(skipped)
    if second_search_failed:
        evidence.append("second search failed")
    return _none(evidence, result_query=combined_query)
