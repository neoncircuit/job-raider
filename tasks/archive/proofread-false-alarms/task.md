# Task: Proofread False Alarms

## Goal
Stop two false alarms in the proofread panel: an overclaim word in a sentence about the company, and "Missing Job Title" when the letter names the role in a slightly different form.

## Constraints & Context
- Branch: `task/proofread-false-alarms` in the main checkout. Do not make a clone or a worktree. Do not make a new `.venv` or `node_modules`.
- Live case (2026-12-05), described with made-up names: the sentence "At Acme Labs, you are pioneering tools that help analysts deliver timely insights." was flagged as "Claim not on your CV" (word: deliver) and as weak overlap. The sentence is about the company. It has no "I", "my", "me", "we" or "our".
- Live case (2026-12-05): the letter said "As a Full Stack AI Engineer" two times, but the panel showed "Missing Job Title" and the "Missing role" chip. The posting title was a variant of that text (for example a hyphen, a qualifier in brackets, or a suffix after " - ").
- Code:
  - `ungrounded_overclaim_words` and the overclaim branch of `flag_ungrounded_sentences` in `apps/backend-py/src/generation/cover_letter_grounding.py` flag an overclaim word in any sentence. There is no subject check.
  - `_FIRST_PERSON_OWNER_RE` (same file) already matches "i", "i'm", "i've", "my", "me", "we", "our".
  - `cover_letter_validator.py`: `job_title_mentioned` (about line 488) and `MISSING_JOB_TITLE` (about line 572) use `job.title.lower() in content_lower`. `MISSING_JOB_TITLE` removes 20 content points. `company_mentioned` and `MISSING_COMPANY` use the same exact match.
- Use made-up names only in tests and fixtures. Do not use the user's real CV text, names, employers or projects.
- The grounding suites are the gate. Run both before and after: `python main.py eval grounding` and `python main.py eval grounding --dataset tests/fixtures/eval/grounding_holdout` (from `apps/backend-py`).
- Docstrings with description, arguments and returns on all new functions. Documentation in ASD-STE100 Simplified Technical English, no emojis.

## Plan

```mermaid
flowchart TD
    S[Letter sentence] --> FP{First-person word?}
    FP -- yes --> C[Overclaim and overlap checks, as today]
    FP -- no --> R{Reader or company is the subject?}
    R -- yes --> K[Skip: a statement about the company, not a claim]
    R -- no --> C
    T[Job title] --> N[Normalize: case, hyphens, dashes, ampersand, punctuation]
    N --> Q[Also try the core title: remove text in brackets and after ' - ', ' | ', ' : ' or ',']
    Q --> M{Normalized title or core title in the normalized letter?}
    M -- yes --> OK[Role mentioned]
    M -- no --> MISS[MISSING_JOB_TITLE]
```

| Step | Change |
|---|---|
| F1 | New helper `is_reader_statement(sentence, company)` in `cover_letter_grounding.py`. It returns True when the sentence has no first-person word (`_FIRST_PERSON_OWNER_RE`) and its subject is the reader or the company: it contains "you", "your" or "you're", or it starts with the company name (optionally after "At" or "At the"). It returns False when the sentence contains a number, a duration or a percent. |
| F2 | `flag_ungrounded_sentences` and `ungrounded_overclaim_words` skip a sentence when `is_reader_statement` is True. Add an optional `company` argument where it is needed, with a default that keeps the current behaviour, and pass `job.company` from the validator. |
| F3 | New helper `mentions_job_title(content, title)` in `cover_letter_validator.py` (or a small module next to it). Normalize both texts: lower case; hyphens, en dashes and em dashes become spaces; "&" becomes "and"; other punctuation is removed; spaces are collapsed. Match the normalized full title, or the core title (the title without text in brackets, and without text after " - ", " | ", " : " or ","). A core title with fewer than 2 words does not count. Use it for `job_title_mentioned` and `MISSING_JOB_TITLE`. |
| F4 | Use the same normalization (full name only, no core rule) for `company_mentioned` and `MISSING_COMPANY`, so "Acme-Labs" matches "Acme Labs". |
| F5 | CHANGELOG line under Unreleased. |

## Acceptance Criteria
- [x] Red tests first, made-up names only:
  - a reader statement with an overclaim word ("you ... deliver ...") gives no unsupported overclaim and no weak-overlap flag;
  - "My models were deployed to production." (with no deploy or production word in the CV) is still flagged;
  - "We deployed the service to production." is still flagged;
  - "Your team reduced latency by 40%." is still checked (a number keeps the check);
  - a letter with "Full Stack AI Engineer" matches the titles "Full-Stack AI Engineer", "Full Stack AI Engineer (Workspace)" and "Full Stack AI Engineer - Analytics";
  - a letter without the role still gives `MISSING_JOB_TITLE`;
  - the title "Engineer (Platform)" does not match a letter that only says "engineer" (core title with fewer than 2 words);
  - "Acme-Labs" in a letter matches the company "Acme Labs".
- [x] Run the new tests and see them fail before the change.
- [x] Grounding suites (both datasets): report `micro.precision`, `micro.recall`, `clean_false_positive_rate` and `sentence.false_negatives` before and after. Fixed rule: `micro.recall` must not drop and `sentence.false_negatives` must not rise on either dataset; `clean_false_positive_rate` must not rise. If the rule fails, report the numbers and stop; do not tune after the run.
- [x] Backend checks pass: black, ruff, mypy gate (0 new errors; never `--update`), full pytest.
- [x] The user generates one letter and pastes the "Copy results" output; the two false alarms do not appear when the letter has the same patterns. Result (2026-12-11): the company-sentence pattern passed live. The letter did not name the role, so the title-variant pattern was not tested live; the unit tests above cover it. Details are in `notes.md`.

## Status
`done` (2026-12-11, closed by the user after one live letter; the title-variant fix is covered by unit tests only)
