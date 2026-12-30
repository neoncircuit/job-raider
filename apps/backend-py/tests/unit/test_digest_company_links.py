"""
Company site links in the Telegram digest message.

"Find company links" asks the backend, and "Add company links" puts the links
into the text of "Format digest". These tests run the JavaScript of both nodes
with Node. The digest must stay as it is when the backend gives no links.
"""

from __future__ import annotations

import html
import json
import re
import subprocess
from typing import Any, Dict, List

import pytest

from src.submission.company_site_links import MAX_LINK_JOBS
from tests.unit.test_digest_format import NODE, WORKFLOW_PATH, _format, _node

pytestmark = pytest.mark.skipif(NODE is None, reason="Node is not installed")

TELEGRAM_LIMIT = 4096

HARNESS = """
const DATA = JSON.parse(process.argv[1]);
const $ = () => ({ first: () => ({ json: DATA.digest }) });
const $input = { first: () => ({ json: DATA.reply }) };
const body = new Function("$json", "return " + DATA.body)(DATA.digest);
const items = new Function("$", "$input", DATA.code)($, $input);
process.stdout.write(JSON.stringify({ body: JSON.parse(body), out: items[0].json }));
"""


def _job(number: int, **extra: Any) -> Dict[str, Any]:
    """
    Build one shortlist job.

    Args:
        number: Makes the id, the title, and the company unique.
        **extra: Other fields of the job.

    Returns:
        The job dict; a lower number has a higher score.
    """
    return {
        "job_id": f"id{number}",
        "title": f"Software Engineer {number}",
        "company": f"Company {number}",
        "source": "mycareersfuture",
        "relevance_score": 90 - number,
        "url": f"https://example.test/job/{number}",
        **extra,
    }


def _add_links(digest: Dict[str, Any], reply: Dict[str, Any]) -> Dict[str, Any]:
    """
    Run the request body and the "Add company links" code.

    Args:
        digest: Output of "Format digest".
        reply: Output of "Find company links".

    Returns:
        Dict with ``body`` (the request) and ``out`` (the new digest item).
    """
    data = {
        "digest": digest,
        "reply": reply,
        "body": _node("Find company links")["parameters"]["jsonBody"][3:-2],
        "code": _node("Add company links")["parameters"]["jsCode"],
    }
    result = subprocess.run(
        [str(NODE), "-e", HARNESS, json.dumps(data)],
        capture_output=True,
        text=True,
        check=True,
        timeout=30,
    )
    return dict(json.loads(result.stdout))


def _link(job_id: str, kind: str = "job") -> Dict[str, str]:
    """
    Build one backend link.

    Args:
        job_id: Job ID.
        kind: ``job`` or ``careers``.

    Returns:
        The link dict.
    """
    return {"job_id": job_id, "url": f"https://co.test/{job_id}?a=1&b=2", "kind": kind}


def _blocks(text: str) -> List[str]:
    """
    Return the job blocks of a digest text.

    Args:
        text: The message.

    Returns:
        Blocks that start with a number.
    """
    return [b for b in text.split("\n\n") if re.match(r"<b>\d+\. ", b)]


def test_links_go_to_the_correct_jobs() -> None:
    """A link is on the last line of its own job, and other jobs do not change."""
    digest = _format(
        [_job(1), _job(2, fresh_grad_friendly=True), _job(3, url=""), _job(4)], sent=[]
    )
    out = _add_links(digest, {"links": [_link("id4"), _link("id2", "careers")]})["out"]
    before, after = _blocks(digest["text"]), _blocks(out["text"])
    for old, new in zip(before, after, strict=True):
        if "Engineer 4<" in old:
            old += (
                ' · <a href="https://co.test/id4?a=1&amp;b=2">Apply on company site</a>'
            )
        if "Engineer 2<" in old:
            old += ' · <a href="https://co.test/id2?a=1&amp;b=2">Careers page</a>'
        assert new == old
    assert out["jobs"] == digest["jobs"]


def test_request_has_the_job_ids_in_message_order() -> None:
    """The table rows with names are not job ids."""
    digest = _format([_job(3), _job(1), _job(2)], sent=[])
    assert _add_links(digest, {})["body"] == {"job_ids": ["id1", "id2", "id3"]}


@pytest.mark.parametrize(
    "reply",
    [
        {},
        {"links": []},
        {"error": {"message": "timeout"}},
        {"links": "bad"},
        {"links": [None, {"job_id": "id1"}, {"job_id": "id1", "url": "javascript:1"}]},
        {"links": [_link("other")]},
    ],
)
def test_digest_does_not_change_without_a_usable_link(reply: Dict[str, Any]) -> None:
    """An error, a time-out, or an odd reply gives the same message."""
    digest = _format([_job(1), _job(2)], sent=[])
    assert _add_links(digest, reply)["out"] == digest


def test_digest_with_no_new_jobs_does_not_change() -> None:
    """The short message goes on, also when the backend refuses an empty list."""
    digest = _format([], sent=[])
    result = _add_links(digest, {"error": {"message": "422"}})
    assert result["body"] == {"job_ids": []}
    assert result["out"] == digest


def test_full_digest_with_all_links_fits_in_one_message() -> None:
    """15 jobs with long names and 15 links stay below the Telegram limit."""
    jobs = [
        _job(
            n,
            title=f"Artificial Intelligence Engineer (Permanent, Hybrid) {n}",
            company=f"A Long Company Name Technologies Pte. Ltd. {n}",
            fresh_grad_friendly=n <= 5,
            required_years=1,
            required_years_max=5,
            open_days=20,
            repost_count=1,
        )
        for n in range(1, 16)
    ]
    digest = _format(jobs, sent=[])
    result = _add_links(digest, {"links": [_link(job["job_id"]) for job in jobs]})
    assert len(result["body"]["job_ids"]) == MAX_LINK_JOBS
    text = result["out"]["text"]
    assert text.count("Apply on company site") == 15
    assert len(html.unescape(re.sub(r"<[^>]+>", "", text))) < TELEGRAM_LIMIT


def test_workflow_sends_the_text_with_links_and_continues_on_an_error() -> None:
    """The two nodes sit between the digest text and the table rows."""
    connections = json.loads(WORKFLOW_PATH.read_text(encoding="utf-8"))["connections"]
    chain = ["Format digest", "Find company links", "Add company links"]
    chain.append("Has jobs to record")
    for source, target in zip(chain, chain[1:], strict=False):
        assert [t["node"] for t in connections[source]["main"][0]] == [target]
    find = _node("Find company links")
    assert find["onError"] == "continueRegularOutput"
    assert find["parameters"]["url"].endswith("/api/jobs/company-links")
    assert find["parameters"]["options"]["timeout"] == 100000
    text = _node("Send digest")["parameters"]["text"]
    assert text == "={{ $('Add company links').first().json.text }}"
