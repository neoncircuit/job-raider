"""
Job Raider - Jobs API Routes

API endpoints for job search and retrieval without running full pipeline.

Author: Job Raider
Date: 2026-04-21
"""

import asyncio
from pathlib import Path
from typing import Any, Dict, Optional

from fastapi import APIRouter, BackgroundTasks, HTTPException
from fastapi.responses import FileResponse

from ...models.user_profile import UserProfile
from ...pipeline.shortlist import serialize_listing, serialize_scored_job
from ...scoring.matcher import JobMatcher
from ...scrapers.manager import ScraperManager
from ...scrapers.storage import JobListingStorage
from ...submission.application_files import (
    DEFAULT_RESULTS_DIR,
    application_file_path,
    list_application_files,
)
from ...submission.applied_guard import AppliedGuard
from ...submission.company_site_cache import get_company_site
from ...utils.logger import Components, get_logger
from ...utils.source_geography import listing_matches_requested_locations
from ..models.requests import JobSearchRequest, SemanticSearchRequest
from ..models.responses import SemanticSearchResult
from . import profile as profile_state

router = APIRouter()
logger = get_logger(Components.SCRAPERS)


def _listing_storage() -> JobListingStorage:
    """
    Return the canonical job listing catalog.

    Isolated as a function so tests can point it at a temp directory.

    Returns:
        JobListingStorage rooted at data/listings.
    """
    return JobListingStorage()


def _active_profile() -> Optional[UserProfile]:
    """
    Return the active UserProfile when one is loaded.

    Returns:
        UserProfile, or None when no active profile is stored.
    """
    if (
        not profile_state.active_profile_id
        or profile_state.active_profile_id not in profile_state.stored_profiles
    ):
        return None
    profile_data = profile_state.stored_profiles[profile_state.active_profile_id].get(
        "profile"
    )
    if not profile_data:
        return None
    if isinstance(profile_data, UserProfile):
        return profile_data
    return UserProfile(**profile_data)


@router.get("/sources")
async def get_sources():
    """Return the list of available job scraper sources.

    Sources are derived from ScraperManager's registered scrapers,
    which is the single source of truth for available job boards.

    Returns:
        Dict with 'sources' list of source name strings.
    """
    from ...scrapers.manager import default_search_sources

    manager = ScraperManager()
    default_ids = {source.value for source in default_search_sources()}
    return {
        "sources": [
            {
                "id": source.value,
                "default": source.value in default_ids,
            }
            for source in manager.scrapers.keys()
        ]
    }


@router.post("/search")
async def search_jobs(
    request: JobSearchRequest,
    background_tasks: BackgroundTasks,
):
    """
    Quick job search without running full pipeline.

    Scrapes job listings from specified sources based on keywords
    and locations. Returns raw listings without scoring or filtering.

    Args:
        request: Job search parameters
        background_tasks: FastAPI background tasks

    Returns:
        List of job listings
    """
    # Log incoming request
    logger.info(
        f"[JOBS_SEARCH] Request received - keywords: {request.keywords}, locations: {request.locations}, sources: {request.sources}, limit: {request.limit}"
    )

    # Initialize scrapers
    from ...models.job_listing import JobSource
    from ...scrapers.base import SearchParams

    manager = ScraperManager()
    logger.info(
        f"[JOBS_SEARCH] Scrapers initialized: {[s.value for s in manager.scrapers.keys()]}"
    )

    # Map source names to JobSource enums
    source_map = {
        "linkedin": JobSource.LINKEDIN,
        "jsearch": JobSource.JSEARCH,
        "mycareersfuture": JobSource.MYCAREERSFUTURE,
        "jobstreet": JobSource.JOBSTREET,
        "careersatgov": JobSource.CAREERSATGOV,
        "company_site": JobSource.COMPANY_SITE,
    }
    from ...scrapers.manager import default_search_sources

    source_names = request.sources or [
        source.value for source in default_search_sources()
    ]
    sources = [source_map[s] for s in source_names if s in source_map]
    logger.info(f"[JOBS_SEARCH] Sources selected: {[s.value for s in sources]}")

    # Validate keywords
    if not request.keywords or all(k.strip() == "" for k in request.keywords):
        logger.warning(
            f"[JOBS_SEARCH] Validation failed - empty keywords received: {request.keywords}"
        )
        raise HTTPException(
            status_code=400,
            detail="Keywords are required for job search. Please provide at least one keyword.",
        )

    # Build search params
    location = request.locations[0] if request.locations else None
    params = SearchParams(
        keywords=request.keywords,
        location=location,
        limit=request.limit,
        remote=request.remote_only,
    )

    # Scrape jobs
    try:
        logger.info(
            f"[JOBS_SEARCH] Starting scraping with params: keywords={params.keywords}, location={params.location}"
        )
        logger.info(f"[JOBS_SEARCH] Calling scrapers: {[s.value for s in sources]}")

        collection = manager.search_all(params, sources=sources)
        all_listings = collection.listings
        logger.info(
            f"[JOBS_SEARCH] Scraping complete - total listings: {len(all_listings)}"
        )

        # Filter by location if specified (post-filter to ensure API results match)
        if request.locations:
            logger.info(f"[JOBS_SEARCH] Applying location filter: {request.locations}")
            all_listings = [
                listing
                for listing in all_listings
                if listing_matches_requested_locations(listing, request.locations)
            ]
            logger.info(f"After location filtering: {len(all_listings)} jobs")

        logger.info(
            f"[JOBS_SEARCH] Total jobs after all filtering: {len(all_listings)}"
        )

        # Score jobs if profile is available
        scored_listings = []
        profile = _active_profile()
        if profile:
            try:
                matcher = JobMatcher(fresh_grad_mode=request.fresh_grad_mode)

                for listing in all_listings:
                    try:
                        score_result = matcher.score_job(listing, profile)
                        scored_listings.append((listing, score_result))
                    except Exception as e:
                        logger.warning(f"Failed to score job {listing.job_id}: {e}")
                        scored_listings.append((listing, None))

                # Sort by score if scoring succeeded
                if scored_listings and scored_listings[0][1] is not None:
                    scored_listings.sort(
                        key=lambda x: x[1].total_score if x[1] else 0,
                        reverse=True,
                    )
                    logger.info(
                        f"Scored {len(scored_listings)} jobs using fresh_grad_mode={request.fresh_grad_mode}"
                    )
            except Exception as e:
                logger.warning(f"Profile scoring failed: {e}")
                scored_listings = [(listing, None) for listing in all_listings]
        else:
            # No profile available, return unsorted
            scored_listings = [(listing, None) for listing in all_listings]

        try:
            _listing_storage().upsert_listings(all_listings)
        except Exception as catalog_err:
            logger.warning("Failed to upsert search listings: %s", catalog_err)

        # Cross-source applied annotation before serialize (apply_method)
        guard = AppliedGuard()
        annotated_scored = []
        for listing, score_result in scored_listings:
            flagged = guard.annotate_listings([listing])[0]
            annotated_scored.append((flagged, score_result))
        scored_listings = annotated_scored

        # Convert to response format
        jobs_response = []
        for listing, score_result in scored_listings[: request.limit]:
            if score_result is not None:
                job_data = serialize_scored_job((listing, score_result))
            else:
                job_data = serialize_listing(listing)
            jobs_response.append(job_data)

        logger.info(
            f"[JOBS_SEARCH] Returning {len(jobs_response)} jobs (requested limit: {request.limit})"
        )

        return {
            "total": len(all_listings),
            "fresh_grad_mode": request.fresh_grad_mode,
            "jobs": jobs_response,
        }

    except Exception as e:
        logger.error(f"Job search failed: {e}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Job search failed: {str(e)}",
        )


@router.get("/{job_id}")
async def get_job(job_id: str):
    """
    Get details for a stored job listing.

    Listings are written to the catalog by live search and Discover.

    Args:
        job_id: Job ID

    Returns:
        Job listing details in the Jobs API shape.
    """
    listing = _listing_storage().get_by_id(job_id)
    if listing is None:
        raise HTTPException(
            status_code=404,
            detail=("Job not found. Search or run Discover so the listing is stored."),
        )
    listing = AppliedGuard().annotate_listings([listing])[0]
    return serialize_listing(listing)


def _company_site_enabled() -> bool:
    """
    Read the company site search setting.

    Returns:
        True when the setting is on; False when it is off or cannot be read.
    """
    try:
        from ..settings import get_storage

        return bool(
            get_storage().load_settings().cost_limits.enable_company_site_search
        )
    except Exception as exc:
        logger.warning("Could not load settings for company site search: %s", exc)
        return False


@router.get("/{job_id}/company-site")
async def get_job_company_site(job_id: str, refresh: bool = False):
    """
    Find the job on the company's own site or ATS, with a per-job cache.

    The search runs off the event loop. A cached result is returned unless
    ``refresh`` is true. When the setting is off, no search runs.

    Args:
        job_id: Job ID.
        refresh: Search again even when a result is cached.

    Returns:
        Company site result with level, URL, evidence, and ``cached`` flag.
    """
    listing = _listing_storage().get_by_id(job_id)
    if listing is None:
        raise HTTPException(
            status_code=404,
            detail=("Job not found. Search or run Discover so the listing is stored."),
        )
    if not _company_site_enabled():
        return {
            "level": "disabled",
            "url": None,
            "page_title": None,
            "evidence": [],
            "checked_at": "",
            "query": "",
            "cached": False,
        }
    return await asyncio.to_thread(
        get_company_site,
        job_id,
        listing.company,
        listing.title,
        refresh=refresh,
    )


def _results_root() -> Path:
    """
    Return the pipeline results folder that holds the application files.

    Isolated as a function so tests can point it at a temp directory.

    Returns:
        The default results folder.
    """
    return DEFAULT_RESULTS_DIR


@router.get("/{job_id}/application-files")
async def get_application_files(job_id: str):
    """
    List the generated application files for a job (CV and cover letter).

    Args:
        job_id: Job ID.

    Returns:
        Dict with ``files``: one entry per kind, with availability.
    """
    return {"files": list_application_files(_results_root(), job_id)}


@router.get("/{job_id}/application-files/{kind}")
async def download_application_file(job_id: str, kind: str):
    """
    Download a generated application file as an attachment.

    Args:
        job_id: Job ID.
        kind: ``cv_pdf``, ``cv_docx``, or ``cover_letter``.

    Returns:
        The file, or 404 when it was not generated.
    """
    path = application_file_path(_results_root(), job_id, kind)
    if path is None:
        raise HTTPException(
            status_code=404,
            detail="Application file not found. Run the pipeline to generate it.",
        )
    return FileResponse(
        path,
        filename=path.name,
        content_disposition_type="attachment",
    )


@router.post("/{job_id}/score")
async def score_job(job_id: str):
    """
    Get relevance score for a stored job listing.

    Requires an active profile.

    Args:
        job_id: Job ID

    Returns:
        Serialized listing plus score fields, including total_score.
    """
    profile = _active_profile()
    if profile is None:
        raise HTTPException(
            status_code=400,
            detail="No active profile found. Upload a resume first.",
        )

    listing = _listing_storage().get_by_id(job_id)
    if listing is None:
        raise HTTPException(
            status_code=404,
            detail=("Job not found. Search or run Discover so the listing is stored."),
        )

    listing = AppliedGuard().annotate_listings([listing])[0]

    try:
        score_result = JobMatcher().score_job(listing, profile)
    except Exception as exc:
        logger.error("Job scoring failed for %s: %s", job_id, exc, exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Job scoring failed: {exc}",
        ) from exc

    payload = serialize_scored_job((listing, score_result))
    payload["total_score"] = score_result.total_score
    return payload


@router.post("/{job_id}/classify")
async def classify_job(job_id: str, job_data: Dict[str, Any] = None):
    """
    Classify a job listing with rich metadata using LLM.

    Analyzes job description to extract detailed classifications including:
    - Industry and role category
    - Company size estimation
    - Work environment (pace, team structure)
    - Detailed skill breakdown (technical, soft, domain)
    - Experience validation
    - Management level and impact scope
    - Red flags and concerns

    Args:
        job_id: Job ID
        job_data: Optional job data (title, company, description, etc.)

    Returns:
        Job classification with rich metadata
    """
    try:
        from ...classifiers.job_classifier import JobClassifier
        from ...extractors.paste_job import build_job_listing_from_job_data
        from ...llm.router import create_router

        # Initialize classifier with LLM router
        llm_router = create_router(prefer_local=True)
        classifier = JobClassifier(llm_router=llm_router)

        job_listing = build_job_listing_from_job_data(
            job_id,
            job_data,
            default_title="Software Engineer",
        )

        result = classifier.classify(job_listing, use_llm=True)

        if not result.success or not result.classification:
            raise HTTPException(
                status_code=500,
                detail=f"Classification failed: {', '.join(result.errors)}",
            )

        # Convert classification to dict for response
        classification_dict = result.classification.model_dump()

        return {
            "success": True,
            "job_id": job_id,
            "classification": classification_dict,
            "warnings": result.warnings,
        }

    except Exception as e:
        logger.error(f"Job classification failed: {e}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Classification failed: {str(e)}",
        )


@router.post("/{job_id}/trust-analysis")
async def trust_analysis(
    job_id: str,
    job_data: Dict[str, Any] = None,
    deep: bool = False,
):
    """
    Analyze trustworthiness of a job listing.

    Runs rule-based scam detection with per-category scoring and
    optional LLM-enhanced analysis for subtle signals.

    Returns a trust tier (legitimate/low_risk/moderate_risk/suspicious/likely_scam),
    confidence score, per-category breakdown, and specific reasons for the rating.

    Args:
        job_id: Job ID
        job_data: Optional job data (title, company, description, location, source)
        deep: If True, run LLM-enhanced analysis for deeper evaluation

    Returns:
        Trust analysis with tier, confidence, reasons, and category scores
    """
    try:
        from ...extractors.paste_job import build_job_listing_from_job_data
        from ...scoring.trust_analyzer import TrustAnalyzer

        llm_router = None
        if deep:
            from ...llm.router import create_router

            llm_router = create_router(prefer_local=True)

        analyzer = TrustAnalyzer(llm_router=llm_router)

        job_listing = build_job_listing_from_job_data(job_id, job_data)

        result = analyzer.analyze(job_listing, deep=deep)

        return {
            "success": True,
            "job_id": job_id,
            "trust_analysis": {
                "tier": result.tier.value,
                "tier_display": result.tier.display_name,
                "confidence": result.confidence,
                "risk_score": result.risk_score,
                "is_scam": result.is_scam,
                "category_scores": result.category_scores,
                "indicators": [i.value for i in result.indicators],
                "reasons": result.reasons,
                "llm_summary": result.llm_summary,
                "llm_indicators": result.llm_indicators,
            },
        }

    except Exception as e:
        logger.error(f"Trust analysis failed: {e}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Trust analysis failed: {str(e)}",
        )


@router.post("/{job_id}/apply")
async def apply_to_job(
    job_id: str,
    dry_run: bool = True,
    background_tasks: BackgroundTasks = None,
):
    """
    Apply to a specific job.

    NOTE: This endpoint currently supports dry-run mode only.
    Full auto-apply submission requires LinkedIn Easy Apply integration and
    is planned for future implementation.

    Args:
        job_id: Job ID
        dry_run: Generate resume without submitting (default: True)
        background_tasks: FastAPI background tasks for async processing

    Returns:
        Application result with dry-run information
    """
    logger.info(
        f"[Auto Apply] Application requested for job: {job_id}, dry_run: {dry_run}"
    )

    # Check for active profile
    if not profile_state.active_profile_id:
        logger.warning("[Auto Apply] No active profile found")
        raise HTTPException(
            status_code=400,
            detail="No active profile found. Please upload a resume first.",
        )

    # Get the active profile
    profile = profile_state.stored_profiles.get(profile_state.active_profile_id)
    if not profile:
        logger.error(
            f"[Auto Apply] Profile ID {profile_state.active_profile_id} not found in stored profiles"
        )
        raise HTTPException(
            status_code=404,
            detail=f"Profile {profile_state.active_profile_id} not found",
        )

    logger.info(f"[Auto Apply] Using profile: {profile_state.active_profile_id}")

    # Dry run mode - simulate application without submission
    if dry_run:
        logger.info(f"[Auto Apply] Dry run mode - simulating application for {job_id}")
        return {
            "success": True,
            "job_id": job_id,
            "dry_run": True,
            "message": "Application simulated successfully in dry-run mode. This validates your profile and job data without actually submitting.",
            "application_id": f"dry_run_{job_id}",
            "status": "simulated",
            "next_steps": [
                "For actual submission, please apply directly through the job listing",
                "Full auto-apply is planned for future release",
                "This requires LinkedIn Easy Apply API integration",
            ],
        }

    # Non-dry run: not yet implemented
    logger.warning("[Auto Apply] Non-dry run requested but not yet implemented")
    raise HTTPException(
        status_code=501,
        detail="Full auto-submit not yet implemented. Automatic application submission requires LinkedIn Easy Apply integration. For now, please use dry_run=True or apply directly through the job listing.",
    )


@router.post("/{job_id}/cover-letter")
async def generate_cover_letter(
    job_id: str,
    job_data: Dict[str, Any] = None,
    deep: bool = False,
    review: bool = False,
):
    """Generate a tailored cover letter for a specific job.

    Requires an active profile to have been uploaded. Uses the LLM to
    generate a concise, tailored cover letter connecting the candidate's
    experience to the job requirements. Runs deterministic validation
    automatically; set `?deep=true` for LLM-powered validation.

    Args:
        job_id: Job ID.
        job_data: Optional job data (title, company, description, etc.).
        deep: Whether to use LLM validation.
        review: Whether to run a single-pass drafter-reviewer loop before
            validation.

    Returns:
        Generated cover letter with validation results.
    """
    if not profile_state.active_profile_id:
        raise HTTPException(
            status_code=400,
            detail="No active profile found. Upload a resume first.",
        )

    profile = profile_state.stored_profiles.get(profile_state.active_profile_id)
    if not profile:
        raise HTTPException(
            status_code=404,
            detail=f"Profile {profile_state.active_profile_id} not found",
        )

    try:
        from ...extractors.paste_job import build_job_listing_from_job_data
        from ...generation.cover_letter_service import (
            generate_cover_letter_for_profile,
        )

        raw_profile = profile["profile"]
        user_profile = (
            raw_profile
            if isinstance(raw_profile, UserProfile)
            else UserProfile(**raw_profile)
        )

        job_listing = build_job_listing_from_job_data(job_id, job_data)

        style = "modern"
        if isinstance(job_data, dict):
            raw_style = job_data.get("style", "modern")
            if raw_style in ("modern", "classic"):
                style = raw_style

        return await generate_cover_letter_for_profile(
            job_listing,
            user_profile,
            deep=deep,
            review=review,
            style=style,
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error("Cover letter generation failed: %s", e, exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Cover letter generation failed: {str(e)}",
        )


@router.post("/search/semantic")
async def semantic_search(request: SemanticSearchRequest):
    """Search jobs by semantic similarity to a natural language query.

    Uses the RAG pipeline to find jobs matching the query intent,
    not just keywords. Requires embedding model to be available.

    Args:
        request: Semantic search query and parameters.

    Returns:
        List of jobs ranked by semantic similarity.
    """
    try:
        from ...llm.embedding_client import EmbeddingClient, EmbeddingError
        from ...rag.config import RAGConfig
        from ...rag.vector_store import ChromaStore

        rag_config = RAGConfig.from_yaml("config/rag_config.yaml")
        embedding_client = EmbeddingClient(model=rag_config.embedding.model)

        if not embedding_client.is_model_available():
            raise HTTPException(
                status_code=503,
                detail="Embedding model not available. Pull 'nomic-embed-text' first.",
            )

        # Initialize vector store
        vector_store = ChromaStore(rag_config.vector_store)
        vector_store.initialize()

        # Generate query embedding
        query_embedding = embedding_client.embed(request.query)

        # Search
        results = vector_store.query_similar(
            query_embedding=query_embedding,
            collection="jobs",
            n_results=request.n_results,
            filter_criteria=request.filters,
        )

        # Deduplicate by job_id (keep highest similarity)
        seen: dict = {}
        for r in results:
            job_id = r["metadata"].get("job_id", "")
            sim = r["similarity"]
            if sim < request.min_similarity:
                continue
            if job_id not in seen or sim > seen[job_id]["similarity"]:
                seen[job_id] = r

        # Format response
        semantic_results = []
        for r in sorted(seen.values(), key=lambda x: x["similarity"], reverse=True):
            semantic_results.append(
                SemanticSearchResult(
                    job_id=r["metadata"].get("job_id", ""),
                    similarity_score=r["similarity"],
                    description_snippet=r["document"][:200] if r["document"] else "",
                )
            )

        return {
            "query": request.query,
            "total": len(semantic_results),
            "results": [r.model_dump() for r in semantic_results],
        }

    except HTTPException:
        raise
    except EmbeddingError as e:
        raise HTTPException(status_code=503, detail=f"Embedding service error: {e}")
    except Exception as e:
        logger.error("Semantic search failed: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail=f"Semantic search failed: {e}")


@router.get("/{job_id}/similarity")
async def get_job_similarity(job_id: str):
    """Get semantic similarity score for a job against the user profile.

    Args:
        job_id: Job ID to score.

    Returns:
        Similarity score and breakdown.
    """
    if not profile_state.active_profile_id:
        raise HTTPException(
            status_code=400,
            detail="No active profile found. Upload a resume first.",
        )

    try:
        import numpy as np

        from ...rag.config import RAGConfig
        from ...rag.vector_store import ChromaStore

        rag_config = RAGConfig.from_yaml("config/rag_config.yaml")
        vector_store = ChromaStore(rag_config.vector_store)
        vector_store.initialize()

        # Get profile embeddings
        profile_embeddings = vector_store.get_profile_embeddings("default")
        if not profile_embeddings:
            raise HTTPException(
                status_code=400,
                detail="Profile not indexed. Run the pipeline first.",
            )

        # Get job embeddings
        job_embeddings = vector_store.get_job_embeddings(job_id)
        if not job_embeddings:
            raise HTTPException(
                status_code=404,
                detail=f"Job '{job_id}' not found in vector store.",
            )

        # Compute similarity
        profile_array = np.array(profile_embeddings)
        job_array = np.array(job_embeddings)

        profile_norms = np.linalg.norm(profile_array, axis=1, keepdims=True)
        job_norms = np.linalg.norm(job_array, axis=1, keepdims=True)
        profile_norms = np.where(profile_norms == 0, 1, profile_norms)
        job_norms = np.where(job_norms == 0, 1, job_norms)

        similarity_matrix = np.dot(
            profile_array / profile_norms,
            (job_array / job_norms).T,
        )
        semantic_score = float(np.mean(np.max(similarity_matrix, axis=1)))

        return {
            "job_id": job_id,
            "semantic_score": round(semantic_score, 4),
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error("Similarity check failed: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail=f"Similarity check failed: {e}")
