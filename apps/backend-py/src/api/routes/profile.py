"""
Job Raider - Profile Management API Routes

API endpoints for resume upload and profile management.

Author: Job Raider
Date: 2026-04-21
"""

from __future__ import annotations

import asyncio
import os
import shutil
import uuid
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any, Dict, Optional

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse

from ...extractors.resume_parser import ResumeParser
from ...extractors.target_titles import suggest_target_titles
from ...generation.linkedin_analyzer import LinkedInAnalyzer
from ...generation.profile_formatter import ProfileFormatter
from ...generation.resume_analyzer import ResumeAnalyzer
from ...linkedin.session import LinkedInSession, LinkedInSessionConfig
from ...llm.router import create_router
from ...models.job_listing import ExperienceLevel
from ...models.linkedin_analysis import (
    LinkedInPeopleSearchInput,
    LinkedInPeopleSearchResponse,
    LinkedInPeopleSearchResult,
    LinkedInProfileInput,
)
from ...models.user_profile import ApprenticeshipContract, UserProfile
from ...utils.logger import Components, get_logger

if TYPE_CHECKING:
    from ...llm.router import LLMRouter
from ...utils.text_normalizer import normalize_linkedin_profile_text
from ..models.requests import ProfileUpdateRequest
from ..profile_storage import ProfileStorage

router = APIRouter()
logger = get_logger(Components.SCRAPERS)


def _parse_experience_levels(values: list[str]) -> list[ExperienceLevel]:
    """
    Map string labels to ExperienceLevel enums, skipping unknown values.

    Args:
        values: Experience level labels from the client (e.g. "Entry Level").

    Returns:
        List of recognized ExperienceLevel values.
    """
    by_value = {level.value.lower(): level for level in ExperienceLevel}
    by_name = {level.name.lower(): level for level in ExperienceLevel}
    parsed: list[ExperienceLevel] = []
    for raw in values:
        key = (raw or "").strip().lower()
        if not key:
            continue
        level = by_value.get(key) or by_name.get(key.replace(" ", "_"))
        if level is not None and level not in parsed:
            parsed.append(level)
    return parsed


def _resume_parse_payload(profile_data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """
    Build the resume-parse metadata payload for profile API responses.

    Prefers the value stored on the profile record; falls back to
    ``UserProfile.metadata["resume_parse"]`` for older persisted profiles.

    Args:
        profile_data: Stored profile dict for the active profile.

    Returns:
        Parse metadata dict, or None when unavailable.
    """
    stored = profile_data.get("resume_parse")
    if isinstance(stored, dict) and stored:
        return dict(stored)
    profile = profile_data.get("profile")
    if profile is None:
        return None
    metadata = getattr(profile, "metadata", None)
    if not isinstance(metadata, dict):
        return None
    resume_parse = metadata.get("resume_parse")
    if isinstance(resume_parse, dict) and resume_parse:
        return dict(resume_parse)
    return None


# Module-level singletons for expensive analyzer objects
_llm_router: Optional[LLMRouter] = None
_linkedin_analyzer: Optional[LinkedInAnalyzer] = None


def _active_user_profile() -> Optional[UserProfile]:
    """
    Return the active stored UserProfile when one exists.

    Used to pass career-stage context (education dates, internships,
    projects, years of experience) into LinkedIn analysis.

    Returns:
        UserProfile instance, or None when no active profile is stored.
    """
    if not active_profile_id or active_profile_id not in stored_profiles:
        return None
    entry = stored_profiles[active_profile_id]
    if not isinstance(entry, dict):
        return None
    profile_data = entry.get("profile")
    if profile_data is None:
        return None
    if isinstance(profile_data, UserProfile):
        return profile_data
    try:
        if isinstance(profile_data, dict):
            return UserProfile(**profile_data)
        return UserProfile.model_validate(profile_data)
    except Exception as exc:
        logger.warning("Could not parse stored profile for LinkedIn analysis: %s", exc)
        return None


def _get_linkedin_analyzer() -> LinkedInAnalyzer:
    """
    Return a shared LinkedInAnalyzer instance.

    Lazily initializes the LLMRouter and LinkedInAnalyzer once per process
    to avoid repeated setup overhead on every request.

    Returns:
        Configured LinkedInAnalyzer singleton.
    """
    global _llm_router, _linkedin_analyzer
    if _linkedin_analyzer is None:
        _llm_router = create_router(prefer_local=True)
        _linkedin_analyzer = LinkedInAnalyzer(_llm_router)
    return _linkedin_analyzer


def _get_linkedin_session() -> Optional[LinkedInSession]:
    """
    Build and start an authenticated LinkedInSession if credentials are set.

    Reads LINKEDIN_EMAIL and LINKEDIN_PASSWORD from environment variables.
    Returns None if credentials are missing or the session cannot be started.

    Returns:
        Authenticated LinkedInSession, or None if unavailable.
    """
    email = os.environ.get("LINKEDIN_EMAIL")
    password = os.environ.get("LINKEDIN_PASSWORD")
    if not email or not password:
        logger.warning(
            "LinkedIn credentials not configured; URL fetch/search unavailable."
        )
        return None

    config = LinkedInSessionConfig(email=email, password=password)
    session = LinkedInSession(config)
    if not session.start():
        logger.warning(
            "Failed to start LinkedIn session; URL fetch/search unavailable."
        )
        session.close()
        return None

    return session


def _update_apprenticeship(profile: UserProfile, request: ProfileUpdateRequest) -> None:
    """Apply apprenticeship updates from a profile update request.

    If apprenticeship_field is provided, creates or updates the contract.
    If apprenticeship_field is an empty string, clears the contract.
    If no apprenticeship fields are present in the request, does nothing.

    Args:
        profile: The user profile to update.
        request: The update request containing apprenticeship fields.
    """
    from ...extractors.resume_parser import ResumeParser

    has_apprenticeship_fields = any(
        [
            request.apprenticeship_field is not None,
            request.apprenticeship_duration_months is not None,
            request.apprenticeship_employer is not None,
            request.apprenticeship_start_date is not None,
            request.apprenticeship_end_date is not None,
            request.apprenticeship_is_active is not None,
        ]
    )

    if not has_apprenticeship_fields:
        return

    # Empty string clears the apprenticeship
    if request.apprenticeship_field == "":
        profile.apprenticeship = None
        return

    # Build or update apprenticeship contract
    field = request.apprenticeship_field or (
        profile.apprenticeship.field if profile.apprenticeship else None
    )
    if not field:
        return

    parser = ResumeParser()
    profile.apprenticeship = ApprenticeshipContract(
        field=field,
        duration_months=(
            request.apprenticeship_duration_months
            if request.apprenticeship_duration_months is not None
            else (
                profile.apprenticeship.duration_months
                if profile.apprenticeship
                else None
            )
        ),
        employer=(
            request.apprenticeship_employer
            if request.apprenticeship_employer is not None
            else (profile.apprenticeship.employer if profile.apprenticeship else None)
        ),
        start_date=(
            parser._parse_date(request.apprenticeship_start_date)
            if request.apprenticeship_start_date is not None
            else (profile.apprenticeship.start_date if profile.apprenticeship else None)
        ),
        end_date=(
            parser._parse_date(request.apprenticeship_end_date)
            if request.apprenticeship_end_date is not None
            else (profile.apprenticeship.end_date if profile.apprenticeship else None)
        ),
        is_active=(
            request.apprenticeship_is_active
            if request.apprenticeship_is_active is not None
            else (profile.apprenticeship.is_active if profile.apprenticeship else True)
        ),
    )


# Upload directory - resolve relative to project root so it works
# regardless of the working directory (local dev vs Docker container)
_BASE_DIR = Path(__file__).resolve().parents[3]  # apps/backend-py/
UPLOAD_DIR = Path(os.environ.get("UPLOAD_DIR", str(_BASE_DIR / "data" / "profiles")))
try:
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
except PermissionError:
    logger.warning(
        f"Cannot create upload directory {UPLOAD_DIR}, falling back to /tmp/job-raider/profiles"
    )
    UPLOAD_DIR = Path("/tmp/job-raider/profiles")
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

# Profile state is backed by JSON files on the mounted data volume
# (per-profile files under store/ plus the active_profile.json marker), so
# every uvicorn worker observes the same state. The names below remain
# drop-in compatible with the historical in-memory dict/str that reader
# modules (jobs, pipeline, cover_letter, assessment) reference.
_storage = ProfileStorage(UPLOAD_DIR)
stored_profiles = _storage.profiles
active_profile_id = _storage.active_id


def _persist_state() -> None:
    """Persist the active profile to disk so it survives restarts.

    Delegates to the shared ProfileStorage, which rewrites the active
    profile's per-profile file and the active_profile.json marker
    atomically. Failures are logged and swallowed inside the storage layer.

    Returns:
        None.
    """
    _storage.persist_active()


def _load_state() -> None:
    """Restore persisted profile state at startup.

    Delegates to the shared ProfileStorage, which hydrates the active
    profile from disk and migrates the legacy single-file marker into the
    per-profile store on first run.

    Returns:
        None.
    """
    _storage.load()


# Restore any persisted profile at import time (single-user model).
_load_state()


@router.post("/upload", response_model=Dict[str, Any])
async def upload_resume(
    file: UploadFile = File(..., description="Resume file (PDF or DOCX)"),
):
    """
    Upload and parse a resume to create user profile.

    Accepts PDF or DOCX resume files, parses them to extract
    user profile data, and stores the profile for use in pipeline runs.

    Args:
        file: Uploaded resume file

    Returns:
        Dict with profile_id and resume_path
    """
    # Validate file type
    if not file.filename:
        raise HTTPException(status_code=400, detail="No filename provided")

    ext = os.path.splitext(file.filename)[1].lower()
    if ext not in [".pdf", ".docx", ".doc"]:
        raise HTTPException(
            status_code=400,
            detail="Invalid file type. Only PDF and DOCX files are supported.",
        )

    # Generate unique filename
    profile_id = f"profile_{uuid.uuid4().hex[:12]}"
    filename = f"{profile_id}{ext}"
    filepath = UPLOAD_DIR / filename

    # Save uploaded file
    try:
        with filepath.open("wb") as f:
            shutil.copyfileobj(file.file, f)
    except Exception as e:
        logger.error(f"Failed to save uploaded file: {e}")
        raise HTTPException(status_code=500, detail="Failed to save uploaded file")

        # Parse resume
    try:
        llm_router = create_router(prefer_local=True)
        parser = ResumeParser(llm_router=llm_router)
        profile = parser.parse_file(str(filepath))
        resume_parse = {}
        if isinstance(profile.metadata, dict):
            raw_parse = profile.metadata.get("resume_parse")
            if isinstance(raw_parse, dict):
                resume_parse = dict(raw_parse)

        # Store profile
        stored_profiles[profile_id] = {
            "profile": profile,
            "resume_path": str(filepath),
            "original_filename": file.filename,
            "created_at": datetime.now(),
            "updated_at": datetime.now(),
            "resume_parse": resume_parse,
        }

        # Set as active profile (writes the per-profile file marker so
        # every uvicorn worker observes the new active profile).
        active_profile_id.set(profile_id)

        logger.info(
            "Created profile %s from uploaded resume (parse=%s)",
            profile_id,
            resume_parse,
        )

        return {
            "profile_id": profile_id,
            "resume_path": str(filepath),
            "message": "Resume uploaded and parsed successfully",
            "resume_parse": resume_parse,
        }

    except Exception as e:
        logger.error(f"Failed to parse resume: {e}", exc_info=True)
        # Clean up uploaded file on parse failure
        if filepath.exists():
            filepath.unlink()
        raise HTTPException(
            status_code=500,
            detail=f"Failed to parse resume: {str(e)}",
        )


@router.get("/", response_model=Dict[str, Any])
async def get_profile():
    """
    Get the current active user profile.

    Returns the profile data that will be used for pipeline runs.

    Returns:
        User profile data
    """
    if not active_profile_id:
        raise HTTPException(
            status_code=404,
            detail="No active profile found. Upload a resume first.",
        )

    if active_profile_id not in stored_profiles:
        raise HTTPException(
            status_code=404,
            detail="Active profile not found in storage.",
        )

    profile_data = stored_profiles[active_profile_id]
    profile = profile_data["profile"]

    return {
        "profile_id": str(active_profile_id),
        "resume_path": profile_data["resume_path"],
        "original_filename": profile_data.get("original_filename"),
        "contact_info": {
            "name": profile.name,
            "email": profile.contact.email,
            "phone": profile.contact.phone,
            "location": profile.contact.location,
            "linkedin_url": (
                str(profile.contact.linkedin) if profile.contact.linkedin else None
            ),
            "github_url": (
                str(profile.contact.github) if profile.contact.github else None
            ),
            "portfolio_url": (
                str(profile.contact.portfolio) if profile.contact.portfolio else None
            ),
            "website_url": (
                str(profile.contact.website) if profile.contact.website else None
            ),
        },
        "summary": profile.summary,
        "core_skills": profile.core_skills,
        "target_job": {
            "keywords": profile.targets.keywords,
            "locations": profile.targets.locations,
            "experience_levels": [
                e.value if hasattr(e, "value") else e
                for e in profile.targets.experience_levels
            ],
            "remote_preference": profile.targets.remote_preference,
            "salary_min": profile.targets.salary_min,
            "industries": profile.targets.industries,
            "constraint_mode": profile.targets.constraint_mode,
            "exclude_internships": getattr(
                profile.targets, "exclude_internships", False
            ),
        },
        "skills": [
            {
                "name": s.name,
                "category": (
                    s.category.value if hasattr(s.category, "value") else s.category
                ),
                "proficiency": (
                    s.proficiency.value
                    if s.proficiency and hasattr(s.proficiency, "value")
                    else s.proficiency
                ),
                "years_of_experience": s.years_of_experience,
            }
            for s in profile.skills
        ],
        "projects": [
            {
                "name": p.name,
                "description": p.description,
                "technologies": p.technologies,
                "url": str(p.url) if p.url else None,
                "start_date": p.start_date.isoformat() if p.start_date else None,
                "end_date": p.end_date.isoformat() if p.end_date else None,
                "highlights": p.highlights,
                "role": p.role,
            }
            for p in profile.projects
        ],
        "work_experience": [
            {
                "company": we.company,
                "title": we.title,
                "location": we.location,
                "start_date": we.start_date.isoformat() if we.start_date else None,
                "end_date": we.end_date.isoformat() if we.end_date else None,
                "current": we.current,
                "description": we.description,
                "highlights": we.highlights,
                "technologies": we.technologies,
            }
            for we in profile.experience
        ],
        "education": [
            {
                "institution": e.school,
                "degree": e.degree,
                "field_of_study": e.description,
                "graduation_date": e.end_date.isoformat() if e.end_date else None,
                "gpa": e.gpa,
                "honors": e.honors,
                "coursework": e.coursework,
            }
            for e in profile.education
        ],
        "certifications": [
            {
                "name": c.name,
                "issuer": c.issuer,
                "issue_date": c.issue_date.isoformat() if c.issue_date else None,
                "expiration_date": (
                    c.expiration_date.isoformat() if c.expiration_date else None
                ),
                "credential_id": c.credential_id,
            }
            for c in profile.certifications
        ],
        "languages": profile.languages,
        "years_of_experience": profile.years_of_experience,
        # Application-specific fields
        "visa_status": (
            profile.visa_status.value
            if profile.visa_status and hasattr(profile.visa_status, "value")
            else profile.visa_status
        ),
        "visa_expiration_date": (
            profile.visa_expiration_date.isoformat()
            if profile.visa_expiration_date
            else None
        ),
        "salary_expectation_min": profile.salary_expectation_min,
        "salary_expectation_max": profile.salary_expectation_max,
        "salary_currency": profile.salary_currency,
        "notice_period_weeks": profile.notice_period_weeks,
        "willing_to_relocate": profile.willing_to_relocate,
        "preferred_work_locations": profile.preferred_work_locations,
        "apprenticeship": (
            {
                "field": profile.apprenticeship.field,
                "duration_months": profile.apprenticeship.duration_months,
                "employer": profile.apprenticeship.employer,
                "start_date": (
                    profile.apprenticeship.start_date.isoformat()
                    if profile.apprenticeship.start_date
                    else None
                ),
                "end_date": (
                    profile.apprenticeship.end_date.isoformat()
                    if profile.apprenticeship.end_date
                    else None
                ),
                "is_active": profile.apprenticeship.is_active,
            }
            if profile.apprenticeship
            else None
        ),
        "created_at": profile_data["created_at"].isoformat(),
        "updated_at": profile_data["updated_at"].isoformat(),
        "resume_parse": _resume_parse_payload(profile_data),
    }


@router.put("/")
async def update_profile(request: ProfileUpdateRequest):
    """
    Update the active user profile.

    Allows editing specific fields of the user profile.

    Args:
        request: Profile update request

    Returns:
        Updated profile data
    """
    if not active_profile_id:
        raise HTTPException(
            status_code=404,
            detail="No active profile found. Upload a resume first.",
        )

    profile_data = stored_profiles[active_profile_id]
    profile = profile_data["profile"]

    # Update contact info
    if request.name is not None:
        profile.name = request.name
    if request.email is not None:
        profile.contact.email = request.email
    if request.phone is not None:
        profile.contact.phone = request.phone
    if request.location is not None:
        profile.contact.location = request.location
    if request.linkedin_url is not None:
        profile.contact.linkedin = request.linkedin_url
    if request.github_url is not None:
        profile.contact.github = request.github_url
    if request.portfolio_url is not None:
        profile.contact.portfolio = request.portfolio_url

    # Update target job
    if request.target_keywords is not None:
        profile.targets.keywords = request.target_keywords
    if request.target_locations is not None:
        profile.targets.locations = request.target_locations
    if request.target_experience is not None:
        profile.targets.experience_levels = _parse_experience_levels(
            request.target_experience
        )
    if request.remote_preference is not None:
        profile.targets.remote_preference = request.remote_preference
    if request.salary_min is not None:
        profile.targets.salary_min = request.salary_min
    if request.constraint_mode is not None:
        if request.constraint_mode in ("filter", "boost"):
            profile.targets.constraint_mode = request.constraint_mode
    if request.exclude_internships is not None:
        profile.targets.exclude_internships = request.exclude_internships

    # Update apprenticeship contract
    _update_apprenticeship(profile, request)

    # Update timestamp
    profile_data["updated_at"] = datetime.now()

    # Persist the edit so it survives restarts.
    _persist_state()

    logger.info(f"Updated profile {active_profile_id}")

    return {"message": "Profile updated successfully"}


@router.post("/suggest-targets")
async def suggest_profile_targets() -> Dict[str, Any]:
    """
    Suggest job-title keywords for the active profile without saving.

    Returns:
        ``suggestions`` job titles and ``source`` ``llm`` or ``fallback``.

    Raises:
        HTTPException: 404 when no active profile exists.
    """
    if not active_profile_id or active_profile_id not in stored_profiles:
        raise HTTPException(
            status_code=404,
            detail="No active profile found. Upload a resume first.",
        )
    profile_data = stored_profiles[active_profile_id]
    profile = profile_data["profile"]
    if not isinstance(profile, UserProfile):
        raise HTTPException(status_code=404, detail="No active profile found.")
    llm_router = create_router(prefer_local=True)
    result = suggest_target_titles(profile, llm_router)
    return {"suggestions": result.titles, "source": result.source}


@router.get("/export")
async def export_profile():
    """
    Export the active profile as JSON.

    Returns:
        Profile data in JSON format
    """
    if not active_profile_id:
        raise HTTPException(
            status_code=404,
            detail="No active profile found. Upload a resume first.",
        )

    profile_data = stored_profiles[active_profile_id]
    profile = profile_data["profile"]

    # Convert to dict (Pydantic model)
    return profile.model_dump()


def _coerce_user_profile(raw: Any) -> UserProfile:
    """
    Normalize a stored profile value to a ``UserProfile`` instance.

    Args:
        raw: Stored profile object (``UserProfile`` or dict).

    Returns:
        Validated ``UserProfile``.

    Raises:
        HTTPException: When the stored value cannot be parsed.
    """
    if isinstance(raw, UserProfile):
        return raw
    try:
        if isinstance(raw, dict):
            return UserProfile(**raw)
        return UserProfile.model_validate(raw)
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Stored profile could not be parsed for PDF export: {exc}",
        ) from exc


@router.get("/export.pdf")
async def export_profile_pdf():
    """
    Export the active profile as a structured summary PDF.

    Returns a readable profile report (identity, summary, experience,
    education, skills, certifications). Empty sections are omitted.
    Existing JSON ``GET /export`` is unchanged.

    Returns:
        FileResponse streaming ``application/pdf``.
    """
    if not active_profile_id:
        raise HTTPException(
            status_code=404,
            detail="No active profile found. Upload a resume first.",
        )

    if active_profile_id not in stored_profiles:
        raise HTTPException(
            status_code=404,
            detail="Active profile not found in storage.",
        )

    profile_data = stored_profiles[active_profile_id]
    profile = _coerce_user_profile(profile_data["profile"])

    safe_name = (
        "".join(
            ch if ch.isalnum() or ch in ("-", "_") else "_"
            for ch in (profile.name or "profile").strip()
        ).strip("_")
        or "profile"
    )
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"profile_{safe_name}_{timestamp}"

    formatter = ProfileFormatter()
    result = formatter.format_pdf(profile=profile, filename=filename)

    if not result.success or not result.pdf_path:
        raise HTTPException(
            status_code=500,
            detail="; ".join(result.errors) or "PDF generation failed",
        )

    return FileResponse(
        path=result.pdf_path,
        media_type="application/pdf",
        filename=Path(result.pdf_path).name,
    )


@router.post("/analyze")
async def analyze_resume(
    file: UploadFile = File(..., description="Resume file (PDF or DOCX)"),
    job_description: str = Form(
        default=None, description="Optional job description for comparison"
    ),
):
    """
    Analyze a resume and provide AI-powered insights.

    Accepts PDF or DOCX resume files and provides general analysis
    or job-specific analysis if a job description is provided.

    Args:
        file: Uploaded resume file
        job_description: Optional job description for comparison

    Returns:
        Resume analysis results with scores and recommendations
    """
    # Validate file type
    if not file.filename:
        raise HTTPException(status_code=400, detail="No filename provided")

    ext = os.path.splitext(file.filename)[1].lower()
    if ext not in [".pdf", ".docx", ".doc"]:
        raise HTTPException(
            status_code=400,
            detail="Invalid file type. Only PDF and DOCX files are supported.",
        )

    # Save uploaded file temporarily
    temp_filepath = UPLOAD_DIR / f"temp_{uuid.uuid4().hex[:12]}{ext}"

    try:
        # Save uploaded file
        with temp_filepath.open("wb") as f:
            shutil.copyfileobj(file.file, f)

        # Parse resume with LLM for full extraction
        llm_router = create_router(prefer_local=True)
        parser = ResumeParser(llm_router=llm_router)
        profile = parser.parse_file(str(temp_filepath))

        # Create analyzer
        analyzer = ResumeAnalyzer(llm_router)

        # Run analysis
        if job_description:
            # Job-specific analysis from pasted JD text
            from ...extractors.paste_job import build_job_listing_from_paste

            job = build_job_listing_from_paste(
                title="Target Position",
                company="Target Company",
                description=job_description,
                location="Not specified",
            )

            analysis = analyzer.analyze_job_specific(
                profile, job, resume_path=file.filename
            )
        else:
            # General analysis
            analysis = analyzer.analyze_general(profile, resume_path=file.filename)

        logger.info(f"Completed resume analysis for: {file.filename}")

        # Return analysis results
        return {
            "overall_score": analysis.overall_score,
            "competitive_edge": analysis.competitive_edge,
            "summary": analysis.summary,
            "key_strengths": analysis.key_strengths,
            "key_improvements": analysis.key_improvements,
            "skills_assessment": [
                {
                    "skill_name": s.skill_name,
                    "proficiency_level": s.proficiency_level,
                    "years_experience": s.years_experience,
                    "is_industry_relevant": s.is_industry_relevant,
                    "improvement_suggestions": s.improvement_suggestions,
                }
                for s in analysis.skills_assessment
            ],
            "experience_insights": [
                {
                    "company": e.company,
                    "title": e.title,
                    "period": e.period,
                    "strengths": e.strengths,
                    "gaps": e.gaps,
                    "achievements_to_highlight": e.achievements_to_highlight,
                }
                for e in analysis.experience_insights
            ],
            "project_insights": [
                {
                    "name": p.name,
                    "technologies": p.technologies,
                    "impact_score": p.impact_score,
                    "strengths": p.strengths,
                    "improvements": p.improvements,
                }
                for p in analysis.project_insights
            ],
            "resume_improvements": analysis.resume_improvements,
            "skill_gaps": analysis.skill_gaps,
            "next_steps": analysis.next_steps,
            "target_alignment_score": analysis.target_alignment_score,
            "competitive_advantages": analysis.competitive_advantages,
            "competitive_gaps": analysis.competitive_gaps,
            "analyzed_at": analysis.analyzed_at.isoformat(),
            "analysis_type": analysis.analysis_type,
        }

    except Exception as e:
        logger.error(f"Failed to analyze resume: {e}", exc_info=True)
        raise HTTPException(
            status_code=500, detail=f"Failed to analyze resume: {str(e)}"
        )

    finally:
        # Clean up temporary file
        if temp_filepath.exists():
            temp_filepath.unlink()


def _fetch_linkedin_profile_text_sync(profile_url: str) -> str:
    """
    Fetch LinkedIn profile text using the sync Playwright session.

    Must run in a worker thread (e.g. via asyncio.to_thread) because the
    sync Playwright API cannot be used inside the asyncio event loop.

    Args:
        profile_url: LinkedIn profile URL to fetch.

    Returns:
        Fetched profile text, or "" if unavailable.
    """
    session = _get_linkedin_session()
    if not session:
        logger.warning(
            "LinkedIn credentials/session unavailable; "
            "analyzing from provided text only."
        )
        return ""
    try:
        return session.fetch_profile_text(profile_url) or ""
    except Exception as e:
        logger.warning(f"Failed to fetch LinkedIn profile: {e}")
        return ""
    finally:
        session.close()


def _search_linkedin_people_sync(input_data: "LinkedInPeopleSearchInput"):
    """
    Run a LinkedIn people search using the sync Playwright session.

    Must run in a worker thread because the sync Playwright API cannot be
    used inside the asyncio event loop.

    Args:
        input_data: People search query parameters.

    Returns:
        Raw search result dicts, or None if the session is unavailable.
    """
    session = _get_linkedin_session()
    if not session:
        return None
    try:
        return session.search_people(
            keywords=input_data.keywords,
            name=input_data.name,
            title=input_data.title,
            company=input_data.company,
            location=input_data.location,
            limit=input_data.limit,
        )
    finally:
        session.close()


@router.post("/analyze-linkedin")
async def analyze_linkedin(input_data: LinkedInProfileInput):
    """
    Analyze a LinkedIn profile and provide inbound attraction insights.

    Accepts a LinkedIn profile URL, raw text, structured fields, or any
    combination. If a profile_url is provided and LinkedIn credentials are
    configured, the profile content is fetched and merged with any supplied
    text before analysis.

    Args:
        input_data: LinkedIn profile input (URL, raw text, and/or structured fields)

    Returns:
        LinkedIn profile analysis results with scores and recommendations
    """
    try:
        analyzer = _get_linkedin_analyzer()

        if input_data.raw_text and input_data.raw_text.strip():
            input_data.raw_text = normalize_linkedin_profile_text(input_data.raw_text)

        if input_data.profile_url and input_data.profile_url.strip():
            # Sync Playwright cannot run inside the asyncio event loop, so
            # the whole session lifecycle happens in a worker thread.
            fetched_text = await asyncio.to_thread(
                _fetch_linkedin_profile_text_sync, input_data.profile_url.strip()
            )
            if fetched_text:
                fetched_text = normalize_linkedin_profile_text(fetched_text)
                existing_raw = input_data.raw_text or ""
                input_data.raw_text = (
                    f"FETCHED LINKEDIN PROFILE ({input_data.profile_url}):\n"
                    f"{fetched_text}\n\n{existing_raw}"
                ).strip()

        analysis = await analyzer.analyze_async(
            input_data, user_profile=_active_user_profile()
        )

        logger.info("Completed LinkedIn profile analysis")

        return {
            "overall_score": analysis.overall_score,
            "summary": analysis.summary,
            "career_stage": analysis.career_stage,
            "intern_seeking": analysis.intern_seeking,
            "career_stage_label": analysis.career_stage_label,
            "section_scores": [
                {
                    "section_name": s.section_name,
                    "score": s.score,
                    "weight": s.weight,
                    "feedback": s.feedback,
                }
                for s in analysis.section_scores
            ],
            "insights": [
                {
                    "category": i.category,
                    "observation": i.observation,
                    "recommendation": i.recommendation,
                    "priority": i.priority,
                }
                for i in analysis.insights
            ],
            "keyword_recommendations": analysis.keyword_recommendations,
            "action_plan": analysis.action_plan,
            "generated_headline_options": analysis.generated_headline_options,
            "summary_rewrite_suggestions": analysis.summary_rewrite_suggestions,
            "competitive_edge": analysis.competitive_edge,
            "is_strong_profile": analysis.is_strong_profile,
            "high_priority_insights": [
                {
                    "category": i.category,
                    "observation": i.observation,
                    "recommendation": i.recommendation,
                    "priority": i.priority,
                }
                for i in analysis.high_priority_insights
            ],
            "weighted_overall_score": analysis.weighted_overall_score,
            "metadata": analysis.metadata,
            "analyzed_at": analysis.analyzed_at.isoformat(),
        }

    except Exception as e:
        logger.error(f"Failed to analyze LinkedIn profile: {e}", exc_info=True)
        raise HTTPException(
            status_code=500, detail=f"Failed to analyze LinkedIn profile: {str(e)}"
        )


@router.post("/search-linkedin", response_model=LinkedInPeopleSearchResponse)
async def search_linkedin_people(input_data: LinkedInPeopleSearchInput):
    """
    Search LinkedIn people by name, title, company, keywords, or location.

    Requires LINKEDIN_EMAIL and LINKEDIN_PASSWORD environment variables.

    Args:
        input_data: People search query parameters.

    Returns:
        LinkedIn people search results.
    """
    try:
        # Sync Playwright cannot run inside the asyncio event loop, so the
        # whole session lifecycle happens in a worker thread.
        raw_results = await asyncio.to_thread(_search_linkedin_people_sync, input_data)
    except Exception as e:
        logger.error(f"LinkedIn people search failed: {e}", exc_info=True)
        raise HTTPException(
            status_code=500, detail=f"LinkedIn people search failed: {str(e)}"
        )

    if raw_results is None:
        raise HTTPException(
            status_code=503,
            detail=(
                "LinkedIn search is unavailable. "
                "Configure LINKEDIN_EMAIL and LINKEDIN_PASSWORD."
            ),
        )

    results = [LinkedInPeopleSearchResult(**r) for r in raw_results]
    return LinkedInPeopleSearchResponse(
        query=input_data.model_dump(exclude={"limit"}),
        total=len(results),
        results=results,
    )
