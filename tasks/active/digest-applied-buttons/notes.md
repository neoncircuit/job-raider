# Scratchpad & Notes

## Observations
- 2026-12-15: the digest showed an Alphaeus role (MyCareersFuture) that the user applied for on MyCareersFuture on 2026-12-14. The user did not mark it in Job Raider, so `AppliedGuard` did not know it.
- `AppliedGuard` (`apps/backend-py/src/submission/applied_guard.py`) matches on job id, then listing URL, then company and title. `POST /api/applications/external` records an application made elsewhere and syncs the applied tracker; the Jobs page "I applied elsewhere" uses it.
- Telegram keeps an update for 24 hours. A tap made when the laptop stays off for more than 24 hours can be lost. Each recorded tap gets a confirmation, so the user can see when a tap was not recorded.
- The digest data table is `job_raider_sent_jobs` (`job_id`, `sent_on`). n8n stays running after the digest; the wake script stops only the backend that it started.

## A0 answers
-

## Results
-

## Blockers / Questions
-
