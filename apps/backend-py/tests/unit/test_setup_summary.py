"""Tests for the check results that setup.sh shows in its summary."""

import re
from pathlib import Path

SETUP_SCRIPT = Path(__file__).resolve().parents[4] / "setup.sh"
KNOWN_STATUSES = {"PASS", "WARN", "FAIL"}


def test_setup_records_only_statuses_that_the_summary_knows() -> None:
    """The summary shows an unknown status as a failure, so none is permitted."""
    script = SETUP_SCRIPT.read_text(encoding="utf-8")

    statuses = set(re.findall(r'record_check "([^"]*)"', script))

    assert statuses
    assert statuses <= KNOWN_STATUSES
