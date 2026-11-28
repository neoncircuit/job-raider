"""
Job Raider - API Request Models

Pydantic models for API request validation and parsing.

Author: Job Raider
Date: 2026-04-21
"""

from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field, field_validator, model_validator

from ...models.pipeline_stage import DISCOVER_LAST_STAGE as _DISCOVER_LAST_STAGE
from ...models.pipeline_stage import STAGE_ORDER
from ...scoring.scam_detector import DEFAULT_SCAM_ACTION, DEFAULT_SCAM_THRESHOLD
from ...utils.text_normalizer import normalize_user_prose

# Stage values in execution order, from the single stage list in
# ``models/pipeline_stage.py``.
PIPELINE_STAGE_ORDER = tuple(stage.value for stage in STAGE_ORDER)
DISCOVER_LAST_STAGE = _DISCOVER_LAST_STAGE.value

# Accepted by pipeline/search request models. Careers@Gov is a delayed
# dump adapter (opt-in via CAREERSATGOV_ENABLED). Company site is opt-in
# via COMPANY_SITES_ENABLED.
KNOWN_JOB_SOURCES = frozenset(
    {
        "linkedin",
        "jsearch",
        "mycareersfuture",
        "careersatgov",
        "jobstreet",
        "company_site",
    }
)


def _validate_known_job_sources(v: Optional[List[str]]) -> Optional[List[str]]:
    """Reject source ids that are not known or reserved.

    Args:
        v: Source ids from the client, or None for defaults.

    Returns:
        The same list when every id is known.

    Raises:
        ValueError: If any id is outside ``KNOWN_JOB_SOURCES``.
    """
    if v is not None:
        invalid = set(v) - KNOWN_JOB_SOURCES
        if invalid:
            raise ValueError(f"Invalid sources: {invalid}")
    return v


def _normalize_cover_letter_content(value: str) -> str:
    """Normalize cover letter body text for validate/explain/export requests.

    Args:
        value: Raw cover letter content from the client.

    Returns:
        Cleaned content capped at 12,000 characters.
    """
    if not value or not value.strip():
        return value
    original = value.strip()
    cleaned = normalize_user_prose(original, max_chars=12000)
    return cleaned if cleaned else original


class PipelineStartRequest(BaseModel):
    """Request to start a new pipeline run."""

    # Search parameters
    keywords: List[str] = Field(..., description="Job keywords to search for")
    locations: List[str] = Field(..., description="Job locations to search in")
    sources: Optional[List[str]] = Field(
        default=None,
        description=(
            "Job sources (linkedin, jsearch, mycareersfuture, jobstreet, "
            "careersatgov, company_site)"
        ),
    )

    # Pipeline options
    dry_run: bool = Field(default=True, description="Run in dry-run mode")
    skip_submission: bool = Field(default=False, description="Skip submission stage")
    mode: str = Field(
        default="discover",
        description="discover = scrape through score/RAG only; full = include apply stages",
    )
    min_score: int = Field(
        default=60, ge=0, le=100, description="Minimum relevance score"
    )
    scam_threshold: float = Field(
        default=DEFAULT_SCAM_THRESHOLD,
        ge=0.0,
        le=1.0,
        description="Scam detection threshold",
    )
    scam_action: Literal["drop", "flag"] = Field(
        default=DEFAULT_SCAM_ACTION,
        description="drop removes flagged postings; flag keeps them",
    )
    max_jobs: int = Field(
        default=20, ge=1, le=100, description="Maximum jobs to present"
    )
    fresh_grad_mode: bool = Field(
        default=False,
        description="Score with fresh graduate weights (projects/education over experience)",
    )

    # Submission pacing (full mode only)
    submission_delay: float = Field(
        default=2.0,
        ge=0.5,
        le=60.0,
        description="Seconds between submissions",
    )
    max_submissions_per_hour: int = Field(
        default=30,
        ge=1,
        le=100,
        description="Maximum submissions per hour",
    )

    # Stage control
    stop_at: Optional[str] = Field(
        default=None,
        description="Stop after this stage (discover mode allows up to rag_rank)",
    )

    # Profile (optional - will use existing if not provided)
    profile_data: Optional[Dict[str, Any]] = Field(
        default=None,
        description="User profile data (if not using stored profile)",
    )

    @field_validator("sources")
    @classmethod
    def validate_sources(cls, v: Optional[List[str]]) -> Optional[List[str]]:
        """Validate sources are known or reserved values."""
        return _validate_known_job_sources(v)

    @field_validator("mode")
    @classmethod
    def validate_mode(cls, v: str) -> str:
        """Validate pipeline mode."""
        allowed = {"discover", "full"}
        if v not in allowed:
            raise ValueError(f"Invalid mode: {v}. Must be one of {allowed}")
        return v

    @field_validator("stop_at")
    @classmethod
    def validate_stop_at(cls, v: Optional[str]) -> Optional[str]:
        """Validate the stop stage name.

        Args:
            v: Stage name from the client, or None to run to the mode's end.

        Returns:
            The same stage name when valid.

        Raises:
            ValueError: If the stage name is unknown.
        """
        if v is not None and v not in PIPELINE_STAGE_ORDER:
            raise ValueError(f"Invalid stage: {v}")
        return v

    @model_validator(mode="after")
    def validate_stop_at_for_mode(self) -> "PipelineStartRequest":
        """Reject discover-mode stop stages past ``rag_rank``.

        Returns:
            The validated request.

        Raises:
            ValueError: If discover mode asks to stop after an apply stage.
        """
        if (
            self.mode == "discover"
            and self.stop_at is not None
            and PIPELINE_STAGE_ORDER.index(self.stop_at)
            > PIPELINE_STAGE_ORDER.index(DISCOVER_LAST_STAGE)
        ):
            raise ValueError(
                f"Discover mode stops at {DISCOVER_LAST_STAGE} or earlier; "
                f"got {self.stop_at}"
            )
        return self


class JobSearchRequest(BaseModel):
    """Request to search for jobs without running full pipeline."""

    keywords: List[str] = Field(
        ..., description="Job keywords to search for", min_length=1
    )
    locations: List[str] = Field(..., description="Job locations to search in")
    sources: Optional[List[str]] = Field(
        default=None,
        description=(
            "Job sources (linkedin, jsearch, mycareersfuture, jobstreet, "
            "careersatgov, company_site)"
        ),
    )
    limit: int = Field(default=50, ge=1, le=200, description="Maximum results")
    remote_only: bool = Field(default=False, description="Remote positions only")
    fresh_grad_mode: bool = Field(
        default=False,
        description="Enable fresh graduate scoring mode (prioritizes projects/education over experience)",
    )

    @field_validator("keywords")
    @classmethod
    def validate_keywords(cls, v: List[str]) -> List[str]:
        """Validate that keywords are not empty strings."""
        if not v or all(k.strip() == "" for k in v):
            raise ValueError(
                "Keywords cannot be empty. Please provide at least one valid keyword."
            )
        # Filter out empty strings
        return [k for k in v if k.strip()]

    @field_validator("sources")
    @classmethod
    def validate_sources(cls, v: Optional[List[str]]) -> Optional[List[str]]:
        """Validate sources are known or reserved values."""
        return _validate_known_job_sources(v)


class ProfileUpdateRequest(BaseModel):
    """Request to update user profile."""

    # Contact info
    name: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    location: Optional[str] = None
    linkedin_url: Optional[str] = None
    github_url: Optional[str] = None
    portfolio_url: Optional[str] = None

    # Target job preferences
    target_keywords: Optional[List[str]] = None
    target_locations: Optional[List[str]] = None
    target_experience: Optional[List[str]] = None
    remote_preference: Optional[bool] = None
    salary_min: Optional[float] = None
    constraint_mode: Optional[str] = None
    exclude_internships: Optional[bool] = None

    # Apprenticeship/Traineeship contract (optional)
    apprenticeship_field: Optional[str] = None
    apprenticeship_duration_months: Optional[int] = None
    apprenticeship_employer: Optional[str] = None
    apprenticeship_start_date: Optional[str] = None
    apprenticeship_end_date: Optional[str] = None
    apprenticeship_is_active: Optional[bool] = None

    # Skills (would normally be more complex)
    skills: Optional[List[Dict[str, Any]]] = None
    projects: Optional[List[Dict[str, Any]]] = None
    experience: Optional[List[Dict[str, Any]]] = None
    education: Optional[List[Dict[str, Any]]] = None


class BulkApplyRequest(BaseModel):
    """Request to apply to multiple jobs."""

    job_ids: List[str] = Field(..., description="Job IDs to apply to")
    dry_run: bool = Field(
        default=True, description="Generate resumes without submitting"
    )


class JobActionRequest(BaseModel):
    """Request to perform quick action on a job."""

    job_id: str = Field(..., description="Job ID")
    action: str = Field(..., description="Action: save, unsave, hide, unhide, untrack")
    note: Optional[str] = Field(None, description="Optional note")
    metadata: Optional[Dict[str, Any]] = Field(None, description="Additional metadata")

    @field_validator("action")
    @classmethod
    def validate_action(cls, v: str) -> str:
        """Validate action is a known value."""
        valid_actions = {"save", "unsave", "hide", "unhide", "untrack"}
        if v not in valid_actions:
            raise ValueError(f"Invalid action: {v}. Must be one of {valid_actions}")
        return v


class TrackExternalApplicationRequest(BaseModel):
    """Request to track external application."""

    job_id: str = Field(..., description="Unique job ID")
    job_title: str = Field(..., description="Job title")
    company: str = Field(..., description="Company name")
    application_date: Optional[str] = Field(
        None, description="Application date (ISO format)"
    )
    application_method: str = Field(
        default="manual", description="How application was made"
    )
    metadata: Optional[Dict[str, Any]] = Field(None, description="Additional metadata")
    inbound: bool = Field(
        default=False,
        description="Recruiter approached / interview invite without applying",
    )
    interview_invite: bool = Field(
        default=False,
        description="Advance to screening_scheduled; used after applied-elsewhere",
    )


class CreateCustomStatusRequest(BaseModel):
    """Request to create custom status."""

    name: str = Field(..., description="Status name", min_length=1, max_length=50)
    description: str = Field(
        ..., description="Status description", min_length=1, max_length=200
    )
    color: str = Field(default="#6B7280", description="Hex color code")
    icon: Optional[str] = Field(None, description="Icon name")


class SetCustomStatusRequest(BaseModel):
    """Request to set custom status on application."""

    job_id: str = Field(..., description="Job ID")
    custom_status_id: str = Field(..., description="Custom status ID")
    note: Optional[str] = Field(None, description="Optional note")


class UpdateApplicationStatusRequest(BaseModel):
    """Request to update application status."""

    job_id: str = Field(..., description="Job ID")
    status: Optional[str] = Field(
        None, description="New status. Ignored when revert is true."
    )
    note: Optional[str] = Field(None, description="Optional note about the change")
    metadata: Optional[Dict[str, Any]] = Field(
        None,
        description="Optional metadata to merge (for example a job description)",
    )
    revert: bool = Field(
        False,
        description="Restore the previous status from stored history",
    )


class DashboardQueryRequest(BaseModel):
    """Request to query dashboard data."""

    status_filter: Optional[List[str]] = Field(None, description="Filter by statuses")
    company_filter: Optional[List[str]] = Field(None, description="Filter by companies")
    days: Optional[int] = Field(
        None, ge=1, description="Filter by days since application"
    )
    include_hidden: bool = Field(default=False, description="Include hidden jobs")
    include_bookmarked: bool = Field(
        default=True, description="Include bookmarked jobs"
    )
    include_external: bool = Field(
        default=True, description="Include external applications"
    )


class SemanticSearchRequest(BaseModel):
    """Request for semantic job search."""

    query: str = Field(
        ...,
        min_length=1,
        max_length=2000,
        description="Natural language search query",
    )
    n_results: int = Field(
        default=20,
        ge=1,
        le=100,
        description="Maximum results to return",
    )
    min_similarity: float = Field(
        default=0.3,
        ge=0.0,
        le=1.0,
        description="Minimum similarity threshold",
    )
    filters: Optional[Dict[str, Any]] = Field(
        default=None,
        description="Optional metadata filters",
    )


class ManualCoverLetterRequest(BaseModel):
    """Request to generate a cover letter from a manually pasted job description."""

    title: str = Field(..., min_length=1, description="Job title")
    company: str = Field(..., min_length=1, description="Company name")
    description: str = Field(
        ...,
        min_length=50,
        description="Full job description",
    )
    location: Optional[str] = Field(default=None, description="Job location")
    style: Literal["modern", "classic"] = Field(
        default="modern",
        description=(
            "Letter style: modern (achievement-led body) or classic "
            "(traditional salutation and structure). Export still adds "
            "date/sender chrome."
        ),
    )
    writer_model: Optional[str] = Field(
        default=None,
        description=(
            "Optional one-shot model override for cover_letter_writing. "
            "Must be allowed for that task's Settings primary provider "
            "(Anthropic/Gemini catalog or installed Ollama tag). Ignored "
            "when invalid; does not change saved Settings."
        ),
    )

    @field_validator("description")
    @classmethod
    def validate_description_not_empty(cls, v: str) -> str:
        """Ensure the description is not only whitespace."""
        if not v.strip():
            raise ValueError("Description cannot be empty")
        return v

    @field_validator("writer_model")
    @classmethod
    def normalize_writer_model(cls, v: Optional[str]) -> Optional[str]:
        """Strip empty writer model overrides to None."""
        if v is None:
            return None
        cleaned = v.strip()
        return cleaned or None


class CoverLetterValidateRequest(ManualCoverLetterRequest):
    """Request to validate an (edited) cover letter against a job description."""

    content: str = Field(..., min_length=1, description="Cover letter text to validate")
    deep: bool = Field(default=False, description="Run LLM-powered validation")

    @field_validator("content")
    @classmethod
    def normalize_content(cls, v: str) -> str:
        """Apply prose normalization and length cap to cover letter body."""
        return _normalize_cover_letter_content(v)


class CoverLetterExplainRequest(ManualCoverLetterRequest):
    """Request to explain a cover letter's quality in plain language."""

    content: str = Field(..., min_length=1, description="Cover letter text to explain")

    @field_validator("content")
    @classmethod
    def normalize_content(cls, v: str) -> str:
        """Apply prose normalization and length cap to cover letter body."""
        return _normalize_cover_letter_content(v)


class CoverLetterExportRequest(BaseModel):
    """Request to export a cover letter to DOCX or PDF."""

    content: str = Field(..., min_length=1, description="Cover letter body")
    format: str = Field(
        ...,
        description="Export format: docx or pdf",
    )
    company: str = Field(..., min_length=1, description="Company name")
    title: str = Field(..., min_length=1, description="Job title")
    sender_name: Optional[str] = Field(default=None, description="Applicant name")
    sender_email: Optional[str] = Field(default=None, description="Applicant email")
    sender_location: Optional[str] = Field(
        default=None, description="Applicant location"
    )

    @field_validator("content")
    @classmethod
    def normalize_content(cls, v: str) -> str:
        """Apply prose normalization and length cap to cover letter body."""
        return _normalize_cover_letter_content(v)

    @field_validator("format")
    @classmethod
    def validate_format(cls, v: str) -> str:
        """Normalize and validate export format."""
        normalized = v.lower().strip()
        if normalized not in {"docx", "pdf"}:
            raise ValueError("format must be 'docx' or 'pdf'")
        return normalized


class CoverLetterAnalysisExportRequest(BaseModel):
    """
    Request to export a full cover-letter analysis run (JSON or PDF).

    The client assembles the structured payload from the generate + assess
    UI state so model runs are easy to diff. ``format`` selects JSON
    (primary) or a human-readable PDF (secondary).
    """

    format: str = Field(
        default="json",
        description="Export format: json (primary) or pdf (human-readable)",
    )
    analysis: Dict[str, Any] = Field(
        ...,
        description="Structured analysis payload built by the Cover Letter UI",
    )

    @field_validator("format")
    @classmethod
    def validate_analysis_format(cls, v: str) -> str:
        """Normalize and validate analysis export format."""
        normalized = v.lower().strip()
        if normalized not in {"json", "pdf"}:
            raise ValueError("format must be 'json' or 'pdf'")
        return normalized
