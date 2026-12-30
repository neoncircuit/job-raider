"""
Layout of the Telegram digest message.

The "Format digest" Code node in ``automation/n8n/morning-digest.json`` builds
the message text. These tests run that JavaScript with Node and sample jobs,
then check the layout: a header line, one block of three lines for each job, a
blank line between blocks, a readable label for the job source, and a
"View job" link in place of the full address.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional
from zoneinfo import ZoneInfo

import pytest

# apps/backend-py/tests/unit/test_digest_format.py -> the project root is parents[4]
REPO_ROOT = Path(__file__).resolve().parents[4]
WORKFLOW_PATH = REPO_ROOT / "automation" / "n8n" / "morning-digest.json"

MIN_NODE_MAJOR = 18  # n8n Code nodes use modern syntax such as ``??``


def _node_major(binary: str) -> int:
    """
    Return the major version of a Node binary.

    Args:
        binary: Path to a ``node`` executable.

    Returns:
        The major version number, or 0 when the binary does not run.
    """
    try:
        out = subprocess.run(
            [binary, "-v"], capture_output=True, text=True, timeout=10, check=True
        ).stdout
    except (OSError, subprocess.SubprocessError):
        return 0
    return int(out.strip().lstrip("v").split(".")[0] or 0)


def _find_node() -> Optional[str]:
    """
    Find a Node binary new enough to run the n8n Code node.

    The PATH Node comes first (CI). On a developer machine the system Node can
    be old, so the newest nvm Node is the fallback.

    Returns:
        The path to a usable ``node``, or None when there is none.
    """
    candidates = [shutil.which("node") or ""]
    nvm_nodes = sorted(
        (Path.home() / ".nvm" / "versions" / "node").glob("v*/bin/node"),
        key=lambda path: [int(part) for part in path.parts[-3].lstrip("v").split(".")],
        reverse=True,
    )
    candidates += [str(path) for path in nvm_nodes]
    for binary in candidates:
        if binary and _node_major(binary) >= MIN_NODE_MAJOR:
            return binary
    return None


NODE = _find_node()
pytestmark = pytest.mark.skipif(
    NODE is None, reason=f"Node {MIN_NODE_MAJOR} or later is not installed"
)

HARNESS = """
const DATA = JSON.parse(process.argv[1]);
const $ = (name) => ({ first: () => ({ json: DATA[name] }) });
const $input = { all: () => DATA.sent.map((job) => ({ json: job })) };
const run = new Function("$", "$input", DATA.code);
process.stdout.write(JSON.stringify(run($, $input)));
"""


def _node(name: str) -> Dict[str, Any]:
    """
    Return one node of the committed workflow by name.

    Args:
        name: The node name, for example ``Format digest``.

    Returns:
        The node object from the workflow file.
    """
    workflow = json.loads(WORKFLOW_PATH.read_text(encoding="utf-8"))
    return next(node for node in workflow["nodes"] if node["name"] == name)


def _format(
    jobs: List[Dict[str, Any]],
    sent: List[str],
    *,
    source_health: Optional[List[Dict[str, Any]]] = None,
    sent_on: str = "",
) -> Dict[str, Any]:
    """
    Run the "Format digest" code with sample jobs.

    Args:
        jobs: The shortlist jobs that the "Read shortlist" node returns.
        sent: The job ids already in the sent-jobs data table.
        source_health: Source rows of the run status.
        sent_on: The date of those table rows.

    Returns:
        The ``json`` of the first item that the code returns.
    """
    status_payload: Dict[str, Any] = {
        "status": "completed",
        "source_health": source_health or [],
    }
    data = {
        "code": _node("Format digest")["parameters"]["jsCode"],
        "Settings": {"top_n": 10},
        "Read shortlist": {"jobs": jobs},
        "Read run status": {"body": status_payload, **status_payload},
        "sent": [{"job_id": job_id, "sent_on": sent_on} for job_id in sent],
    }
    result = subprocess.run(
        [str(NODE), "-e", HARNESS, json.dumps(data)],
        capture_output=True,
        text=True,
        check=True,
        timeout=30,
    )
    items = json.loads(result.stdout)
    return items[0]["json"]


SAMPLE_JOBS: List[Dict[str, Any]] = [
    {
        "job_id": "a1",
        "title": "Software Engineer",
        "company": "Kopi & Co",
        "relevance_score": 83,
        "open_days": 3,
        "url": "https://example.test/job/a1?x=1&y=2",
    },
    {
        "job_id": "b2",
        "title": "Full Stack Developer <AI>",
        "company": "Basil Technologies",
        "relevance_score": 85,
        "open_days": 19,
        "repost_count": 1,
        "url": "https://example.test/job/b2",
    },
    {
        "job_id": "c3",
        "title": "Data Engineer",
        "company": "Applied Co",
        "relevance_score": 90,
        "already_applied": True,
        "url": "https://example.test/job/c3",
    },
]


def test_digest_has_a_header_and_one_block_per_job() -> None:
    """A header line names the job count; each job is a numbered block."""
    text = _format(SAMPLE_JOBS, sent=[])["text"]
    blocks = text.split("\n\n")
    assert blocks[0].startswith("<b>Job Raider digest")
    assert "2 new jobs" in blocks[0]
    assert len(blocks) == 3
    first = blocks[1].split("\n")
    assert first[0] == "<b>1. Full Stack Developer &lt;AI&gt;</b>"
    assert first[1] == "Basil Technologies"
    assert first[2] == "Years not known (ad text not loaded)"
    assert first[3].startswith("Score 85 · Open 19 days · Reposted 1x · ")
    second = blocks[2].split("\n")
    assert second[0] == "<b>2. Software Engineer</b>"
    assert second[1] == "Kopi &amp; Co"
    assert second[3].startswith("Score 83 · Open 3 days · ")


def test_digest_links_say_view_job_and_hide_the_address() -> None:
    """Each block ends in a "View job" link; the address is not shown as text."""
    text = _format(SAMPLE_JOBS, sent=[])["text"]
    assert '<a href="https://example.test/job/b2">View job</a>' in text
    assert '<a href="https://example.test/job/a1?x=1&amp;y=2">View job</a>' in text
    visible = re.sub(r'<a href="[^"]*">View job</a>', "View job", text)
    assert "example.test" not in visible
    assert " | " not in text


def test_digest_drops_applied_and_sent_jobs() -> None:
    """Applied jobs and jobs sent before are not in the message or the table rows."""
    result = _format(SAMPLE_JOBS, sent=["a1"])
    assert "Software Engineer" not in result["text"]
    assert "Data Engineer" not in result["text"]
    assert "1 new job" in result["text"]
    assert _sent_ids(result) == ["b2"]


def _sent_ids(result: Dict[str, Any]) -> List[str]:
    """
    Return the job ids of a digest, without the company and title rows.

    Args:
        result: Output of the "Format digest" code.

    Returns:
        Job ids in digest order.
    """
    ids = [row["job_id"] for row in result["jobs"]]
    return [job_id for job_id in ids if not job_id.startswith("seen|")]


def _copy(
    job_id: str,
    source: str,
    company: str = "MAVERICKS CONSULTING PTE. LTD.",
    title: str = "Junior Full-Stack Developer",
    score: int = 80,
) -> Dict[str, Any]:
    """
    Build one shortlist job from a source.

    Args:
        job_id: The id that the source gives.
        source: Source key.
        company: Company name.
        title: Job title.
        score: Relevance score.

    Returns:
        The job row.
    """
    return {
        "job_id": job_id,
        "source": source,
        "company": company,
        "title": title,
        "relevance_score": score,
    }


def test_job_from_another_source_is_not_sent_again() -> None:
    """The next digest skips the copy, also when the first copy is gone."""
    first = _format([_copy("js1", "jsearch")], sent=[])
    recorded = [row["job_id"] for row in first["jobs"]]
    again = _copy("mcf1", "mycareersfuture", "Mavericks Consulting", score=95)
    other = _copy("mcf2", "mycareersfuture", title="Data Engineer")
    result = _format([again, other], sent=recorded)
    assert _sent_ids(result) == ["mcf2"]


def test_copy_of_a_job_sent_before_this_rule_is_skipped() -> None:
    """Old table rows have only the id; the shortlist gives the names."""
    jobs = [_copy("js1", "jsearch"), _copy("li1", "linkedin")]
    result = _format(jobs, sent=["js1"])
    assert result["jobs"] == []


def test_two_copies_in_one_digest_are_sent_once() -> None:
    """The copy with the higher score stays."""
    jobs = [_copy("js1", "jsearch", score=70), _copy("li1", "linkedin", score=75)]
    assert _sent_ids(_format(jobs, sent=[])) == ["li1"]


def _days_ago(days: int) -> str:
    """
    Return a past date in the form of the table column ``sent_on``.

    Args:
        days: Number of days before today in Singapore.

    Returns:
        The date as YYYY-MM-DD.
    """
    today = datetime.now(ZoneInfo("Asia/Singapore"))
    return (today - timedelta(days=days)).strftime("%Y-%m-%d")


@pytest.mark.parametrize(("days", "kept"), [(1, []), (29, []), (32, ["js2"])])
def test_repost_from_the_same_source_waits_30_days(days: int, kept: List[str]) -> None:
    """A repost gets a new id, so the company and title decide for 30 days."""
    first = _format([_copy("js1", "jsearch")], sent=[])
    recorded = [row["job_id"] for row in first["jobs"]]
    again = _copy("js2", "jsearch", "Mavericks Consulting")
    result = _format([again], sent=recorded, sent_on=_days_ago(days))
    assert _sent_ids(result) == kept


def test_copy_from_another_source_is_skipped_after_30_days() -> None:
    """The 30 days are only for the same source."""
    first = _format([_copy("js1", "jsearch")], sent=[])
    recorded = [row["job_id"] for row in first["jobs"]]
    result = _format([_copy("li1", "linkedin")], sent=recorded, sent_on=_days_ago(90))
    assert result["jobs"] == []


def test_two_openings_with_one_name_in_one_digest_are_sent_once() -> None:
    """The opening with the higher score stays, also from one source."""
    jobs = [_copy("js1", "jsearch", score=70), _copy("js2", "jsearch", score=75)]
    assert _sent_ids(_format(jobs, sent=[])) == ["js2"]


def test_other_title_from_the_same_company_is_sent() -> None:
    """The company alone does not make a repeat."""
    first = _format([_copy("js1", "jsearch")], sent=[])
    recorded = [row["job_id"] for row in first["jobs"]]
    other = _copy("js2", "jsearch", title="Data Engineer")
    result = _format([other], sent=recorded, sent_on=_days_ago(1))
    assert _sent_ids(result) == ["js2"]


@pytest.mark.parametrize("missing", ["company", "title"])
def test_jobs_without_a_name_are_not_compared(missing: str) -> None:
    """An empty company or title says nothing about the job."""
    jobs = [_copy("js1", "jsearch"), _copy("li1", "linkedin")]
    result = _format([{**job, missing: ""} for job in jobs], sent=[])
    assert _sent_ids(result) == ["js1", "li1"]


def test_every_table_row_has_the_sent_date() -> None:
    """The company and title rows use the same two columns."""
    rows = _format([_copy("js1", "jsearch")], sent=[])["jobs"]
    assert len(rows) == 2
    assert all(set(row) == {"job_id", "sent_on"} and row["sent_on"] for row in rows)


def test_digest_sources_with_errors_line() -> None:
    """A failing source adds one line after the header with labels and counts."""
    jobs = [
        {
            "job_id": "z1",
            "title": "Engineer",
            "company": "Acme",
            "relevance_score": 60,
            "url": "https://example.test/z1",
        }
    ]
    health = [
        {
            "source": "linkedin",
            "searches": 7,
            "failed": 7,
            "skipped": 0,
            "listings": 0,
            "first_error": "HTTP 500",
        },
        {
            "source": "jsearch",
            "searches": 7,
            "failed": 1,
            "skipped": 6,
            "listings": 0,
            "first_error": "HTTP 429",
        },
    ]
    text = _format(jobs, sent=[], source_health=health)["text"]
    assert "Sources with errors:" in text
    assert "LinkedIn (7 of 7)" in text
    assert "JSearch (7 of 7)" in text
    blocks = text.split("\n\n")
    assert blocks[1].startswith("Sources with errors:")


def test_digest_open_days_uses_day_for_one() -> None:
    """One open day uses the singular word day."""
    jobs = [
        {
            "job_id": "d1",
            "title": "Intern",
            "company": "Demo Co",
            "relevance_score": 70,
            "open_days": 1,
            "url": "https://example.test/job/d1",
        },
        {
            "job_id": "d3",
            "title": "Engineer",
            "company": "Demo Co",
            "relevance_score": 71,
            "open_days": 3,
            "url": "https://example.test/job/d3",
        },
    ]
    text = _format(jobs, sent=[])["text"]
    assert "Open 1 day ·" in text
    assert "Open 3 days ·" in text
    assert "Open 1 days" not in text


def test_digest_with_no_new_jobs_keeps_the_short_message() -> None:
    """With nothing new, the message is the one-line 'no new jobs' text."""
    result = _format(SAMPLE_JOBS, sent=["a1", "b2"])
    assert result["text"] == "Job Raider digest: no new jobs today (3 scored)."
    assert result["jobs"] == []


def test_digest_with_no_new_jobs_still_shows_source_errors() -> None:
    """A quiet day caused by failing sources still names those sources."""
    health = [
        {
            "source": "mycareersfuture",
            "searches": 7,
            "failed": 6,
            "skipped": 0,
            "listings": 9,
            "first_error": "HTTP 504",
        },
    ]
    result = _format(SAMPLE_JOBS, sent=["a1", "b2"], source_health=health)
    assert result["text"] == (
        "Job Raider digest: no new jobs today (3 scored).\n\n"
        "Sources with errors: MyCareersFuture (6 of 7)"
    )
    assert result["jobs"] == []


def _meta_line(source: Optional[str]) -> str:
    """
    Return the score line of a one-job digest for a given source.

    Args:
        source: The ``source`` value of the job, or None to leave it out.

    Returns:
        The last line of the job block.
    """
    job: Dict[str, Any] = {"job_id": "s1", "title": "Analyst", "company": "Co"}
    job.update({"relevance_score": 80, "open_days": 2})
    if source is not None:
        job["source"] = source
    text = _format([job], sent=[])["text"]
    return text.split("\n\n")[1].split("\n")[-1]


@pytest.mark.parametrize(
    ("source", "label"),
    [
        ("linkedin", "LinkedIn"),
        ("jsearch", "JSearch"),
        ("mycareersfuture", "MyCareersFuture"),
        ("jobstreet", "JobStreet"),
        ("careersatgov", "Careers@Gov"),
        ("company_site", "Company site"),
        ("manual", "Manual"),
    ],
)
def test_digest_shows_a_readable_source_label(source: str, label: str) -> None:
    """The source comes after the score, as a readable label."""
    assert _meta_line(source) == f"Score 80 · {label} · Open 2 days"


def test_digest_shows_an_unknown_source_as_it_is() -> None:
    """A source with no label is shown as given, escaped for Telegram."""
    assert _meta_line("new<board>") == "Score 80 · new&lt;board&gt; · Open 2 days"


@pytest.mark.parametrize("source", [None, "", "other"])
def test_digest_leaves_out_a_missing_or_other_source(source: Optional[str]) -> None:
    """No source, an empty source, or ``other`` adds nothing to the line."""
    assert _meta_line(source) == "Score 80 · Open 2 days"


def _block_lines(**fields: Any) -> List[str]:
    """
    Return the lines of a one-job digest block.

    Args:
        **fields: Extra job fields, for example ``required_years``.

    Returns:
        The lines of the job block.
    """
    job = {"job_id": "y1", "title": "Analyst", "company": "Co", "relevance_score": 80}
    text = _format([{**job, **fields}], sent=[])["text"]
    block = next(part for part in text.split("\n\n") if part.startswith("<b>1. "))
    return block.split("\n")


@pytest.mark.parametrize(
    ("fields", "line"),
    [
        ({"required_years": 3.0, "required_years_max": None}, "Asks for 3+ years"),
        ({"required_years": 1.0, "required_years_max": 5.0}, "Asks for 1-5 years"),
        ({"required_years": 0.0, "required_years_max": 2.0}, "Asks for 0-2 years"),
        ({"required_years": 2.5, "required_years_max": None}, "Asks for 2.5+ years"),
        ({"fresh_grad_friendly": True}, "Graduates welcome"),
        (
            {"required_years": 2.0, "fresh_grad_friendly": True},
            "Asks for 2+ years · Graduates welcome",
        ),
        (
            {"required_years": 3.0, "form_required_years": 5.0},
            "Asks for 3+ years",
        ),
        (
            {"required_years": None, "form_required_years": 5.0},
            "5+ years in the job board form, not in the ad",
        ),
        (
            {"required_years": None, "description": "Build APIs."},
            "Years not stated in the ad",
        ),
        ({"description": " "}, "Years not known (ad text not loaded)"),
        ({}, "Years not known (ad text not loaded)"),
    ],
)
def test_digest_shows_what_the_ad_says_about_experience(
    fields: Dict[str, Any], line: str
) -> None:
    """The years and the graduate label come between the company and the score."""
    lines = _block_lines(**fields)
    assert lines[1:3] == ["Co", line]
    assert lines[3].startswith("Score 80")


def test_send_digest_turns_off_link_previews() -> None:
    """Telegram shows no preview card for the first link."""
    fields = _node("Send digest")["parameters"].get("additionalFields", {})
    assert fields.get("disable_web_page_preview") is True


def _invited(job_id: str, title: str, score: int, **extra: Any) -> Dict[str, Any]:
    """
    Build a job whose ad invites fresh graduates.

    Args:
        job_id: The job id.
        title: The job title.
        score: The relevance score.
        **extra: More job fields.

    Returns:
        The shortlist job.
    """
    return {
        "job_id": job_id,
        "title": title,
        "company": f"Company {job_id}",
        "relevance_score": score,
        "fresh_grad_friendly": True,
        "description": "Text",
        **extra,
    }


def _usual(count: int) -> List[Dict[str, Any]]:
    """
    Build high-scoring jobs that do not invite fresh graduates.

    Args:
        count: The number of jobs.

    Returns:
        The jobs, best score first; the last one is an AI job.
    """
    return [
        {
            "job_id": f"u{index}",
            "title": "AI Engineer" if index == count - 1 else f"Developer {index}",
            "company": f"Usual {index}",
            "relevance_score": 90 - index,
        }
        for index in range(count)
    ]


def _titles(text: str) -> List[str]:
    """
    Read the numbered job titles of a digest, in order.

    Args:
        text: The digest message.

    Returns:
        The titles without their numbers.
    """
    return re.findall(r"<b>\d+\. (.*?)</b>", text)


def test_jobs_that_invite_graduates_are_added_to_the_usual_ten() -> None:
    """The invited job comes on top of ten usual jobs; the AI job in tenth place stays."""
    usual = _usual(10)
    result = _format([*usual, _invited("g1", "Junior Developer", 55)], sent=[])
    assert _titles(result["text"]) == [
        "Junior Developer",
        "AI Engineer",
        *[job["title"] for job in usual[:9]],
    ]
    assert "11 new jobs" in result["text"]
    assert {"g1", "u9"} <= {row["job_id"] for row in result["jobs"]}


def test_invited_ai_jobs_come_first_and_at_most_five_are_added() -> None:
    """AI titles lead the graduate section, then the score decides; five is the limit."""
    invited = [
        _invited("g1", "Java Developer", 79),
        _invited("g2", "Web Developer", 78),
        _invited("g3", "Backend Developer", 77),
        _invited("g4", "Cloud Developer", 76),
        _invited("g5", "Mobile Developer", 60),
        _invited("g6", "Machine Learning Engineer", 58),
        _invited("g7", "Generative AI Engineer", 65),
    ]
    text = _format([*_usual(10), *invited], sent=[])["text"]
    assert _titles(text)[:5] == [
        "Generative AI Engineer",
        "Machine Learning Engineer",
        "Java Developer",
        "Web Developer",
        "Backend Developer",
    ]
    assert len(_titles(text)) == 15


def test_ai_jobs_come_first_in_the_usual_list() -> None:
    """An AI job in twelfth place by score leads the list; the score orders the rest."""
    text = _format(_usual(12), sent=[])["text"]
    assert _titles(text) == ["AI Engineer", *[f"Developer {n}" for n in range(9)]]


def test_an_ai_title_needs_the_whole_word() -> None:
    """ "Maintenance" and "Retail" contain the letters "ai" but are not AI jobs."""
    jobs = [
        _invited("g1", "Retail Maintenance Developer", 60),
        _invited("g2", "Developer", 70),
    ]
    assert _titles(_format(jobs, sent=[])["text"])[0] == "Developer"


def test_the_two_sections_have_headings_only_when_there_are_invited_jobs() -> None:
    """Without invited jobs the message has no section heading, as before."""
    with_invited = _format([*_usual(1), _invited("g1", "Developer", 55)], sent=[])
    assert "<b>Fresh graduates invited</b>" in with_invited["text"]
    assert "<b>Other top matches</b>" in with_invited["text"]
    only_invited = _format([_invited("g1", "Developer", 55)], sent=[])["text"]
    assert "Other top matches" not in only_invited
    assert "Fresh graduates invited" not in _format(_usual(2), sent=[])["text"]


def test_a_sent_invited_job_is_not_added_again() -> None:
    """The repeat rules also apply to jobs that invite graduates."""
    jobs = [*_usual(1), _invited("g1", "Developer", 55)]
    assert "Fresh graduates invited" not in _format(jobs, sent=["g1"])["text"]
