"""
Job Raider - Job Matcher

This module provides heuristic relevance scoring for matching
job listings against user profiles.

Author: Job Raider
Date: 2026-04-20
"""

import re
from dataclasses import dataclass
from enum import Enum
from typing import Any, Dict, Iterable, List, Optional, Set

from ..generation.career_stage import should_exclude_intern_listings
from ..models.job_listing import ExperienceLevel, JobListing
from ..models.user_profile import Project, UserProfile
from ..utils.logger import Components, get_logger
from ..utils.source_geography import listing_matches_requested_locations
from .experience_signals import (
    is_fresh_grad_friendly,
    job_required_years,
    job_signal_text,
    structured_required_years,
)
from .filter import JobFilter

# Matches of profile skills in a description that count as a full match
# when the job has no skill list (Step 3.4, R4).
DESCRIPTION_SKILL_TARGET = 4

# Project points in fresh graduate mode (project-scoring task). Having projects
# gives a small base; the rest comes from how relevant the projects are to the
# job. A project is fully relevant when PROJECT_FULL_HITS of its terms occur in
# the job text. The best project and the mean of the best few are combined.
PROJECT_BASE_SHARE = 0.10
PROJECT_FULL_HITS = 3
PROJECT_BEST_SHARE = 0.6
PROJECT_TOP_COUNT = 3

# Fresh graduate mode caps these jobs below the threshold (scoring-calibration
# task): their skills, education, and location points let them pass otherwise.
SENIOR_LEVELS = frozenset(
    {
        ExperienceLevel.SENIOR,
        ExperienceLevel.LEAD,
        ExperienceLevel.PRINCIPAL,
        ExperienceLevel.EXECUTIVE,
    }
)
# Title words that mark a senior job when the listing states no level
# or Mid Level. "Lead" stays in this list for those levels only.
SENIOR_TITLE_RE = re.compile(
    r"\b(senior|sr|principal|staff|lead|head|director)\b", re.IGNORECASE
)
# Strong senior words. "Lead" is not one of them: an Entry Level
# "Lead Generation Analyst" is a sales job, not a lead role.
STRONG_SENIOR_TITLE_RE = re.compile(
    r"\b(senior|sr|staff|principal|head|director)\b", re.IGNORECASE
)


def title_has_strong_senior_word(title: str) -> bool:
    """
    Return True when a title contains a strong senior word.

    The words are senior, sr, staff, principal, head, and director. The match
    is a whole word and ignores case. "Lead" is not a strong word.

    Args:
        title: The job title.

    Returns:
        Whether the title has a strong senior word.
    """
    return bool(STRONG_SENIOR_TITLE_RE.search(title or ""))


def is_senior_role(job: JobListing) -> bool:
    """
    Return True when a job is for a senior, lead, principal, or executive role.

    A senior stated level decides. When the listing states no level or Mid
    Level, a senior title word (for example "Senior" or "Principal") decides:
    MyCareersFuture gives "Senior Software Engineer" jobs the level
    "Executive" or "Professional", which maps to Mid Level. A stated Entry
    Level is a senior role when the title has a strong senior word (senior,
    sr, staff, principal, head, or director). "Lead" alone does not cap an
    Entry Level job (for example "Lead Generation Analyst").

    Args:
        job: The job listing.

    Returns:
        Whether the job is a senior role.
    """
    level = job.experience_level
    if level in SENIOR_LEVELS:
        return True
    if level in (None, ExperienceLevel.NOT_SPECIFIED, ExperienceLevel.MID):
        return bool(SENIOR_TITLE_RE.search(job.title or ""))
    if level == ExperienceLevel.ENTRY:
        return title_has_strong_senior_word(job.title or "")
    return False


# Fresh graduate mode caps jobs that ask for this many years or more (user
# decisions 2026-11-16: 3 in change D, raised to 5 after a live run capped
# almost every Mid Level job), whatever their level. A posting that welcomes
# fresh graduates is not capped for its years.
FRESH_GRAD_MAX_YEARS = 5


def required_years(job: JobListing) -> Optional[float]:
    """
    Return the largest number of years of experience that a job asks for.

    Only structured values count (``JobRequirement.years_of_experience``, for
    example the MyCareersFuture minimum years). Years written only in the
    description text are not read.

    Args:
        job: The job listing.

    Returns:
        The largest stated years, or None when the job states none.
    """
    return structured_required_years(job)


def asks_too_many_years(job: JobListing) -> bool:
    """
    Return True when a job asks for ``FRESH_GRAD_MAX_YEARS`` years or more.

    The minimum years that the posting text states count (change F, user
    decision 2026-11-16); the form field alone never caps. A posting whose text
    welcomes fresh graduates does not count, whatever years it asks for. The
    word "Graduate" in the title alone does not lift the cap.

    Args:
        job: The job listing.

    Returns:
        Whether the job's required years reach the fresh graduate limit.
    """
    years = job_required_years(job)
    if years is None or years < FRESH_GRAD_MAX_YEARS:
        return False
    return not is_fresh_grad_friendly(job_signal_text(job))


def term_in_text(term: str, text: str) -> bool:
    """
    Check whether a term occurs in a text as a whole term.

    The match ignores case. No letter or digit may come just before or just
    after the term, so "ai" does not match "email" and "java" does not match
    "javascript". A space in the term matches any whitespace; every other
    character matches as written, so "c++", "c#", ".net", and "node.js" work.

    Args:
        term: The term, for example a keyword or a skill name.
        text: The text to search.

    Returns:
        True when the term occurs as a whole term.
    """
    words = term.strip().split()
    if not words:
        return False
    pattern = r"\s+".join(re.escape(word) for word in words)
    found = re.search(rf"(?<![a-z0-9]){pattern}(?![a-z0-9])", text, re.IGNORECASE)
    return found is not None


def job_text(job: JobListing) -> str:
    """
    Join the text parts of a job that project terms are matched against.

    Args:
        job: The job listing.

    Returns:
        The title, description, requirement texts, responsibility texts, and
        skill names, separated by new lines.
    """
    parts = [job.title or "", job.description or ""]
    parts.extend(req.text for req in job.requirements)
    parts.extend(resp.text for resp in job.responsibilities)
    parts.extend(skill.name for skill in job.skills)
    return "\n".join(parts)


def project_terms(project: Project, skill_names: Iterable[str]) -> Set[str]:
    """
    Collect the terms that describe what a project used.

    The terms are the project's technologies, and each profile skill that the
    project text (name, description, long description, highlights) names as a
    whole term. Terms shorter than two characters are left out.

    Args:
        project: The profile project.
        skill_names: The profile's skill names.

    Returns:
        The lower-case project terms.
    """
    text = " ".join(
        [
            project.name,
            project.description or "",
            project.long_description or "",
            *project.highlights,
        ]
    )
    terms = {tech.strip().lower() for tech in project.technologies}
    terms.update(
        name.strip().lower() for name in skill_names if term_in_text(name, text)
    )
    return {term for term in terms if len(term) >= 2}


def projects_relevance(job: JobListing, profile: UserProfile) -> float:
    """
    Measure how relevant the profile's projects are to a job, from 0 to 1.

    A project's relevance is the number of its terms (``project_terms``) that
    occur in the job text (``job_text``) as whole terms, divided by
    ``PROJECT_FULL_HITS`` and capped at 1. The result combines the best
    project (``PROJECT_BEST_SHARE``) with the mean of the best
    ``PROJECT_TOP_COUNT`` projects, so one strong project counts more than one
    weak hit in each project.

    Args:
        job: The job listing.
        profile: The user profile.

    Returns:
        The relevance from 0 to 1; 0 when the profile has no projects.
    """
    if not profile.projects:
        return 0.0
    text = job_text(job)
    skill_names = [skill.name for skill in profile.skills if skill.name]
    scores = sorted(
        (
            min(
                sum(term_in_text(term, text) for term in project_terms(p, skill_names))
                / PROJECT_FULL_HITS,
                1.0,
            )
            for p in profile.projects
        ),
        reverse=True,
    )
    top = scores[:PROJECT_TOP_COUNT]
    return PROJECT_BEST_SHARE * top[0] + (1 - PROJECT_BEST_SHARE) * (
        sum(top) / len(top)
    )


class ScoreCategory(str, Enum):
    """Categories of scoring criteria."""

    KEYWORD = "keyword"
    SKILLS = "skills"
    EXPERIENCE = "experience"
    LOCATION = "location"
    PROJECTS = "projects"
    EDUCATION = "education"


@dataclass
class MatchScore:
    """Result of scoring a job listing."""

    job: JobListing
    total_score: int
    passed_threshold: bool
    breakdown: Dict[str, int]
    matched_keywords: List[str]
    missing_skills: List[str]
    recommendation: str  # "apply", "skip", "maybe"
    reasoning: str


class JobMatcher:
    """
    Score job relevance against user profile using heuristics.

    Implements a scoring algorithm with configurable weights and thresholds.
    """

    # Default scoring weights (total 100 points)
    DEFAULT_WEIGHTS = {
        ScoreCategory.KEYWORD: 30,
        ScoreCategory.SKILLS: 40,
        ScoreCategory.EXPERIENCE: 20,
        ScoreCategory.LOCATION: 10,
    }

    # Fresh graduate mode weights (prioritize potential over experience)
    FRESH_GRAD_WEIGHTS = {
        ScoreCategory.PROJECTS: 35,
        ScoreCategory.SKILLS: 30,
        ScoreCategory.EDUCATION: 20,
        ScoreCategory.EXPERIENCE: 10,
        ScoreCategory.LOCATION: 5,
    }

    # Threshold for "worth applying"
    DEFAULT_THRESHOLD = 60
    FRESH_GRAD_THRESHOLD = 50  # Lower threshold for fresh grads

    def __init__(
        self,
        weights: Optional[Dict[str, int]] = None,
        threshold: int = DEFAULT_THRESHOLD,
        min_skill_match: float = 0.5,
        fresh_grad_mode: bool = False,
    ):
        """
        Initialize the job matcher.

        Args:
            weights: Scoring weights for each category
            threshold: Minimum score to be considered "worth applying"
            min_skill_match: Minimum proportion of required skills to match
            fresh_grad_mode: Enable fresh graduate scoring mode
        """
        if fresh_grad_mode:
            self.weights = weights or self.FRESH_GRAD_WEIGHTS
            self.threshold = (
                threshold
                if threshold != self.DEFAULT_THRESHOLD
                else self.FRESH_GRAD_THRESHOLD
            )
        else:
            self.weights = weights or self.DEFAULT_WEIGHTS
            self.threshold = threshold

        self.fresh_grad_mode = fresh_grad_mode
        self.min_skill_match = min_skill_match

        self.logger = get_logger(Components.SCORING)

    def score_job(
        self,
        job: JobListing,
        profile: UserProfile,
    ) -> MatchScore:
        """
        Score a job listing against user profile.

        Args:
            job: Job listing to score
            profile: User profile to match against

        Returns:
            MatchScore with detailed breakdown
        """
        # Only categories in the active weight set (standard vs fresh-grad).
        # Unused modes must not appear as zero rows in assess UI/export.
        breakdown = {category.value: 0 for category in self.weights}
        matched_keywords = []
        missing_skills = []

        if self.fresh_grad_mode:
            # Fresh grad mode: prioritize projects and education
            # 1. Projects/portfolio (0-35 points)
            proj_score = self._score_projects(job, profile)
            breakdown[ScoreCategory.PROJECTS.value] = proj_score

            # 2. Skills match (0-30 points)
            skills_score, missing = self._score_skills(job, profile)
            breakdown[ScoreCategory.SKILLS.value] = skills_score
            missing_skills.extend(missing)

            # 3. Education quality (0-20 points)
            edu_score = self._score_education(job, profile)
            breakdown[ScoreCategory.EDUCATION.value] = edu_score

            # 4. Experience alignment (0-10 points) - reduced weight
            exp_score = self._score_experience(job, profile)
            breakdown[ScoreCategory.EXPERIENCE.value] = exp_score

            # 5. Location fit (0-5 points) - reduced weight
            loc_score = self._score_location(job, profile)
            breakdown[ScoreCategory.LOCATION.value] = loc_score
        else:
            # Standard mode
            # 1. Keyword overlap (0-30 points)
            keyword_score, kw_matches = self._score_keywords(job, profile)
            breakdown[ScoreCategory.KEYWORD.value] = keyword_score
            matched_keywords.extend(kw_matches)

            # 2. Skills match (0-40 points)
            skills_score, missing = self._score_skills(job, profile)
            breakdown[ScoreCategory.SKILLS.value] = skills_score
            missing_skills.extend(missing)

            # 3. Experience alignment (0-20 points)
            exp_score = self._score_experience(job, profile)
            breakdown[ScoreCategory.EXPERIENCE.value] = exp_score

            # 4. Location fit (0-10 points)
            loc_score = self._score_location(job, profile)
            breakdown[ScoreCategory.LOCATION.value] = loc_score

        # Calculate total
        total_score = sum(breakdown.values())

        # 5. Apprenticeship constraint (bonus or filter)
        apprenticeship_bonus = self._apply_apprenticeship_constraint(job, profile)
        if apprenticeship_bonus:
            total_score += apprenticeship_bonus

        intern_mismatch = False
        if should_exclude_intern_listings(profile) and JobFilter._looks_like_internship(
            job
        ):
            intern_mismatch = True
            total_score = min(total_score, max(self.threshold - 15, 0))

        # Fresh graduate mode: a senior role, or a job that asks for too many
        # years, cannot pass, whatever its other points.
        senior_mismatch = self.fresh_grad_mode and (
            is_senior_role(job) or asks_too_many_years(job)
        )
        if senior_mismatch:
            total_score = min(total_score, max(self.threshold - 15, 0))

        # Determine recommendation
        recommendation, reasoning = self._get_recommendation(
            total_score,
            breakdown,
            job,
            profile,
        )

        # Determine if apprenticeship filter blocks this job
        apprenticeship_blocked = self._is_apprenticeship_blocked(job, profile)

        return MatchScore(
            job=job,
            total_score=total_score,
            passed_threshold=(
                total_score >= self.threshold
                and not apprenticeship_blocked
                and not intern_mismatch
                and not senior_mismatch
            ),
            breakdown=breakdown,
            matched_keywords=matched_keywords,
            missing_skills=missing_skills,
            recommendation=recommendation,
            reasoning=reasoning,
        )

    def _score_keywords(
        self,
        job: JobListing,
        profile: UserProfile,
    ) -> tuple[int, List[str]]:
        """
        Score keyword overlap.

        Args:
            job: Job listing
            profile: User profile

        Returns:
            Tuple of (score, matched keywords)
        """
        target_keywords = {k.lower() for k in profile.targets.keywords}
        matched = set()

        # Check title
        for keyword in target_keywords:
            if term_in_text(keyword, job.title):
                matched.add(keyword)

        # Check description
        if job.description:
            for keyword in target_keywords:
                if term_in_text(keyword, job.description):
                    matched.add(keyword)

        # Check requirements
        for req in job.requirements:
            for keyword in target_keywords:
                if term_in_text(keyword, req.text):
                    matched.add(keyword)

        # Calculate score (proportional to matches)
        weight = self.weights[ScoreCategory.KEYWORD]
        if target_keywords:
            score = int(weight * (len(matched) / len(target_keywords)))
        else:
            score = weight // 2  # Partial credit if no targets specified

        return score, list(matched)

    def _score_skills(
        self,
        job: JobListing,
        profile: UserProfile,
    ) -> tuple[int, List[str]]:
        """
        Score skill matching.

        Args:
            job: Job listing
            profile: User profile

        Returns:
            Tuple of (score, missing required skills)
        """
        user_skills = {s.name.lower() for s in profile.skills}
        job_required_skills = {s.name.lower() for s in job.skills if s.is_required}

        if not job_required_skills:
            return self._score_skills_from_description(job, profile)

        matched = user_skills & job_required_skills
        missing = job_required_skills - user_skills

        # Calculate score based on proportion matched
        weight = self.weights[ScoreCategory.SKILLS]
        if job_required_skills:
            match_ratio = len(matched) / len(job_required_skills)
            score = int(weight * match_ratio)
        else:
            score = weight // 2

        return score, list(missing)

    def _score_skills_from_description(
        self,
        job: JobListing,
        profile: UserProfile,
    ) -> tuple[int, List[str]]:
        """
        Score skills when the listing has no structured required skills.

        Used for pasted JDs that only provide a description blob. With no
        mention of the candidate's skills, the score is half the weight (no
        evidence either way). Each mention raises it, up to 85% of the weight
        at ``DESCRIPTION_SKILL_TARGET`` mentions; absence of structure never
        awards the full skills weight. Skills match as whole terms.

        Args:
            job: Job listing (typically paste-built, skills empty).
            profile: User profile with skills.

        Returns:
            Tuple of (score, missing required skills). Missing is empty because
            required skills were never enumerated on the job.
        """
        weight = self.weights[ScoreCategory.SKILLS]
        user_skills = {s.name.lower() for s in profile.skills if s.name}
        description = (job.description or "").lower()

        if not user_skills or not description:
            return weight // 2, []

        matched = {
            skill
            for skill in user_skills
            if len(skill) >= 2 and term_in_text(skill, description)
        }
        half = weight // 2
        # Cap below full weight: structured required skills are more reliable.
        cap = int(weight * 0.85)
        progress = min(len(matched) / DESCRIPTION_SKILL_TARGET, 1.0)
        return half + int((cap - half) * progress), []

    def _score_experience(
        self,
        job: JobListing,
        profile: UserProfile,
    ) -> int:
        """
        Score experience level alignment.

        Args:
            job: Job listing
            profile: User profile

        Returns:
            Experience score (0-20)
        """
        weight = self.weights[ScoreCategory.EXPERIENCE]
        user_years = profile.years_of_experience

        # Define experience level mappings
        level_ranges = {
            ExperienceLevel.ENTRY: (0, 2),
            ExperienceLevel.MID: (2, 5),
            ExperienceLevel.SENIOR: (5, 10),
            ExperienceLevel.LEAD: (10, 15),
            ExperienceLevel.PRINCIPAL: (15, 20),
        }

        # Get expected range for job's level
        job_level = job.experience_level
        if job_level not in level_ranges:
            return weight // 2  # Partial credit for unspecified level

        min_years, max_years = level_ranges[job_level]

        # Score based on alignment
        if min_years <= user_years <= max_years:
            # Perfect match
            return weight
        elif user_years < min_years:
            # Underqualified
            if min_years - user_years <= 1:
                return int(weight * 0.7)  # Close enough
            elif min_years - user_years <= 2:
                return int(weight * 0.4)
            else:
                return int(weight * 0.1)  # Significantly under
        else:
            # Overqualified
            if user_years - max_years <= 2:
                return int(weight * 0.9)  # Slight overqualification is OK
            else:
                return int(weight * 0.5)  # Significant overqualification

    def _score_location(
        self,
        job: JobListing,
        profile: UserProfile,
    ) -> int:
        """
        Score location fit.

        Args:
            job: Job listing
            profile: User profile

        Returns:
            Location score (0-10)
        """
        weight = self.weights[ScoreCategory.LOCATION]

        # Remote preference
        if profile.targets.remote_preference and job.is_remote:
            return weight

        # Check if job location is in targets
        if profile.targets.locations and listing_matches_requested_locations(
            job, profile.targets.locations, include_missing=False
        ):
            return weight

        # Partial credit if remote optional
        work_mode = (
            job.work_mode.value
            if hasattr(job.work_mode, "value")
            else str(job.work_mode or "")
        )
        if work_mode.lower() == "hybrid":
            return int(weight * 0.5)

        # No location match
        return int(weight * 0.2)

    def _score_projects(
        self,
        job: JobListing,
        profile: UserProfile,
    ) -> int:
        """
        Score projects and portfolio work (fresh grad mode).

        A profile with projects gets a small base (``PROJECT_BASE_SHARE`` of
        the weight). The rest of the weight comes from how relevant the
        projects are to this job (``projects_relevance``). The project count
        alone adds nothing. The quality bonus (project URL, highlights) is
        added last, and the total is capped at the weight.

        Args:
            job: Job listing
            profile: User profile

        Returns:
            Project score (0-35)
        """
        weight = self.weights.get(ScoreCategory.PROJECTS, 35)

        # Check if profile has project information
        if not profile.projects:
            return weight // 4  # Minimal credit if no projects listed

        projects = profile.projects
        base = int(weight * PROJECT_BASE_SHARE)
        relevance = projects_relevance(job, profile)
        score = base + round(relevance * (weight - base))

        # Bonus for project quality indicators
        for project in projects:
            if project.url:  # Has GitHub/portfolio link
                score += int(weight * 0.03)
            if project.highlights:  # Has detailed achievements
                score += int(weight * 0.02)

        # Cap at weight
        return min(score, weight)

    def _score_education(
        self,
        job: JobListing,
        profile: UserProfile,
    ) -> int:
        """
        Score education quality (fresh grad mode).

        Args:
            job: Job listing
            profile: User profile

        Returns:
            Education score (0-20)
        """
        weight = self.weights.get(ScoreCategory.EDUCATION, 20)

        if not profile.education:
            return weight // 3  # Partial credit if no education info

        score = 0
        highest_degree_score = 0

        relevant_majors = [
            "computer science",
            "software engineering",
            "data science",
            "computer engineering",
            "information technology",
            "mathematics",
            "statistics",
            "physics",
            "electrical engineering",
            "informatics",
        ]

        for edu in profile.education:
            degree_lower = edu.degree.lower() if edu.degree else ""

            # Score degree level
            if (
                "bachelor" in degree_lower
                or "b.s." in degree_lower
                or "bs " in degree_lower
            ):
                degree_score = int(weight * 0.6)
            elif (
                "master" in degree_lower
                or "m.s." in degree_lower
                or "ms " in degree_lower
            ):
                degree_score = int(weight * 0.8)
            elif "phd" in degree_lower or "doctor" in degree_lower:
                degree_score = int(weight * 0.9)
            else:
                degree_score = int(weight * 0.3)

            # Bonus for relevant major (check both degree string and school)
            major_keywords = degree_lower + " " + edu.school.lower()
            if any(relevant in major_keywords for relevant in relevant_majors):
                degree_score += int(weight * 0.15)

            # Bonus for GPA
            if edu.gpa:
                if edu.gpa >= 3.5:
                    degree_score += int(weight * 0.1)
                elif edu.gpa >= 3.0:
                    degree_score += int(weight * 0.05)

            # Bonus for honors
            if edu.honors:
                degree_score += int(weight * 0.05)

            # Track highest degree score
            if degree_score > highest_degree_score:
                highest_degree_score = degree_score

        score = highest_degree_score
        return min(score, weight)

    def _apply_apprenticeship_constraint(
        self,
        job: JobListing,
        profile: UserProfile,
    ) -> int:
        """Apply apprenticeship boost to matching jobs.

        In boost mode, adds bonus points when the job aligns with the
        apprenticeship field. Returns 0 if no apprenticeship or if in
        filter mode.

        Args:
            job: Job listing to evaluate.
            profile: User profile with optional apprenticeship contract.

        Returns:
            Bonus points (0 or 20).
        """
        contract = profile.apprenticeship
        if not contract or not contract.is_active:
            return 0
        if profile.targets.constraint_mode != "boost":
            return 0

        if self._job_matches_field(job, contract.field):
            return 20

        return 0

    def _is_apprenticeship_blocked(
        self,
        job: JobListing,
        profile: UserProfile,
    ) -> bool:
        """Check if an apprenticeship filter constraint blocks this job.

        In filter mode, returns True when the job does NOT match the
        required apprenticeship field.

        Args:
            job: Job listing to evaluate.
            profile: User profile with optional apprenticeship contract.

        Returns:
            True if the job is blocked by the apprenticeship constraint.
        """
        contract = profile.apprenticeship
        if not contract or not contract.is_active:
            return False
        if profile.targets.constraint_mode != "filter":
            return False

        return not self._job_matches_field(job, contract.field)

    @staticmethod
    def _job_matches_field(job: JobListing, field: str) -> bool:
        """Check if a job listing matches a required field of work.

        Searches the job title, description, and requirements for
        keywords from the field string.

        Args:
            job: Job listing to check.
            field: Required field of work (e.g. 'AI/ML').

        Returns:
            True if the job matches the field.
        """
        field_terms = [
            term.lower().strip()
            for term in field.replace("/", " ").split()
            if term.strip()
        ]
        searchable = f"{job.title} {job.description or ''}".lower()
        for req in job.requirements:
            searchable += f" {req.text.lower()}"
        for skill in job.skills:
            searchable += f" {skill.name.lower()}"

        return any(term_in_text(term, searchable) for term in field_terms)

    def _get_recommendation(
        self,
        total_score: int,
        breakdown: Dict[str, int],
        job: JobListing,
        profile: UserProfile,
    ) -> tuple[str, str]:
        """
        Generate recommendation and reasoning.

        Args:
            total_score: Total score
            breakdown: Score breakdown
            job: Job listing
            profile: User profile

        Returns:
            Tuple of (recommendation, reasoning)
        """
        if total_score >= self.threshold * 1.2:
            # Very strong match
            return (
                "apply",
                f"Strong match ({total_score}/100). Keywords and skills align well.",
            )
        elif total_score >= self.threshold:
            # Good match
            return "apply", f"Good match ({total_score}/100). Meets minimum threshold."
        elif total_score >= self.threshold * 0.7:
            # Maybe
            return (
                "maybe",
                f"Possible match ({total_score}/100). Some gaps but consider applying.",
            )
        else:
            # Poor match
            return "skip", f"Weak match ({total_score}/100). Missing key requirements."

    def rank_jobs(
        self,
        jobs: List[JobListing],
        profile: UserProfile,
        limit: Optional[int] = None,
    ) -> List[MatchScore]:
        """
        Score and rank multiple jobs.

        Args:
            jobs: List of job listings to score
            profile: User profile to match against
            limit: Maximum number of results to return

        Returns:
            List of MatchScore objects sorted by total_score
        """
        scores = [self.score_job(job, profile) for job in jobs]
        scores.sort(key=lambda s: s.total_score, reverse=True)

        if limit:
            scores = scores[:limit]

        return scores

    def get_top_jobs(
        self,
        jobs: List[JobListing],
        profile: UserProfile,
        n: int = 3,
    ) -> List[JobListing]:
        """
        Get top N jobs for a profile.

        Args:
            jobs: List of job listings
            profile: User profile
            n: Number of top jobs to return

        Returns:
            List of top N JobListing objects
        """
        scores = self.rank_jobs(jobs, profile, limit=n)
        return [score.job for score in scores if score.passed_threshold]


class SkillMatcher:
    """
    Specialized matcher for skill-based filtering.

    Provides more granular skill matching capabilities.
    """

    @staticmethod
    def get_skill_overlap(
        job: JobListing,
        profile: UserProfile,
    ) -> Dict[str, Any]:
        """
        Get detailed skill overlap analysis.

        Args:
            job: Job listing
            profile: User profile

        Returns:
            Dictionary with overlap details
        """
        user_skill_names = {s.name.lower() for s in profile.skills}
        job_skill_names = {s.name.lower() for s in job.skills}

        matched_skills = user_skill_names & job_skill_names
        missing_required = {
            s.name
            for s in job.skills
            if s.is_required and s.name.lower() not in user_skill_names
        }
        extra_skills = user_skill_names - job_skill_names

        return {
            "matched_count": len(matched_skills),
            "matched_skills": list(matched_skills),
            "missing_required_count": len(missing_required),
            "missing_required_skills": list(missing_required),
            "extra_skills_count": len(extra_skills),
            "extra_skills": list(extra_skills),
            "overlap_percentage": (
                len(matched_skills) / len(job_skill_names) * 100
                if job_skill_names
                else 0
            ),
        }

    @staticmethod
    def categorize_skill_match(
        job: JobListing,
        profile: UserProfile,
    ) -> str:
        """
        Categorize the skill match level.

        Args:
            job: Job listing
            profile: User profile

        Returns:
            Category: "excellent", "good", "partial", or "poor"
        """
        overlap = SkillMatcher.get_skill_overlap(job, profile)
        overlap_pct = overlap["overlap_percentage"]

        if overlap_pct >= 80:
            return "excellent"
        elif overlap_pct >= 60:
            return "good"
        elif overlap_pct >= 40:
            return "partial"
        else:
            return "poor"
