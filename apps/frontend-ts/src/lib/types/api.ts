// TypeScript interfaces mirroring backend Pydantic models.
// Source of truth: apps/backend-py/src/api/models/responses.py and apps/backend-py/src/models/

// ── Enums ─────────────────────────────────────────────────────────────────────

export type PipelineStatus =
  "pending" | "running" | "completed" | "failed" | "cancelled";
export type ExperienceLevel =
  | "Entry Level"
  | "Mid Level"
  | "Senior"
  | "Lead"
  | "Principal"
  | "Executive"
  | "Internship"
  | "Not Specified";
export type JobType =
  | "Full-time"
  | "Part-time"
  | "Contract"
  | "Internship"
  | "Temporary"
  | "Freelance"
  | "Remote";
export type WorkMode = "On-site" | "Remote" | "Hybrid";
export type SkillCategory =
  | "programming_language"
  | "framework"
  | "tool"
  | "cloud"
  | "database"
  | "language"
  | "soft_skill"
  | "domain"
  | "other";
export type ProficiencyLevel =
  "Beginner" | "Intermediate" | "Advanced" | "Expert";

// ── Health ────────────────────────────────────────────────────────────────────

export interface HealthCheck {
  name: string;
  status: "healthy" | "degraded" | "unhealthy" | "unknown";
  message: string;
}

export interface HealthResponse {
  status: "healthy" | "degraded" | "unhealthy" | "unknown";
  timestamp: string;
  checks: HealthCheck[];
  summary: Record<string, number>;
}

/** Point-in-time host/container resource readings for the sidebar meter. */
export interface SystemResourcesResponse {
  cpu: { percent: number | null };
  ram: {
    used_mb: number | null;
    total_mb: number | null;
    percent: number | null;
  };
  gpu: {
    name: string;
    utilization_percent: number;
    memory_used_mb: number;
    memory_total_mb: number;
    memory_percent: number;
    temperature_celsius: number | null;
  } | null;
}

// ── Pipeline ──────────────────────────────────────────────────────────────────

export interface PipelineStartRequest {
  keywords: string[];
  locations: string[];
  sources?: string[] | null;
  dry_run: boolean;
  skip_submission?: boolean;
  /** discover = scrape through score/RAG; full = include apply stages */
  mode?: "discover" | "full";
  min_score: number;
  scam_threshold: number;
  max_jobs: number;
  /** Score with fresh-graduate weights (junior roles boosted). */
  fresh_grad_mode?: boolean;
  /** Seconds between submissions (0.5 to 60). Full mode only. */
  submission_delay?: number;
  /** Hourly submission cap (1 to 100). Full mode only. */
  max_submissions_per_hour?: number;
  /** Last stage to run. Discover mode allows up to `rag_rank`. */
  stop_at?: string | null;
}

export interface PipelineStatusResponse {
  run_id: string;
  status: PipelineStatus;
  current_stage?: string | null;
  stage_progress: number;
  jobs_scraped: number;
  jobs_scored: number;
  jobs_selected: number;
  applications_submitted: number;
  started_at?: string | null;
  estimated_completion?: string | null;
  error_message?: string | null;
  /** Set when the run completed early on purpose (for example: no jobs found). */
  warning_message?: string | null;
  /** Stage values the run will execute, in order. */
  stages_planned?: string[];
  /** Stage values that finished successfully. */
  stages_completed?: string[];
  /**
   * Count of generated resumes and cover letters whose LLM provider was
   * set and was not ``ollama`` (shown as a Cloud badge on the Pipeline page).
   */
  cloud_documents?: number;
  /** Jobs that Select Jobs passed to Generate Resumes (limited by Max Jobs). */
  jobs_for_resumes?: number;
  /** Resumes that Generate Resumes saved. */
  resumes_generated?: number;
  /** Saved resumes whose prose has stock phrases (generic-phrasing detector). */
  resumes_with_stock_phrases?: number;
  /** Per-source scrape health for this run (empty when unknown). */
  source_health?: SourceHealthEntry[];
}

export interface SourceHealthEntry {
  source: string;
  searches: number;
  failed: number;
  skipped: number;
  listings: number;
  first_error?: string | null;
}

export interface JobSourceOption {
  id: string;
  default: boolean;
}

export interface PipelineRun {
  run_id: string;
  status: PipelineStatus;
  created_at: string;
  completed_at?: string | null;
  jobs_scraped?: number;
  jobs_scored?: number;
  jobs_applied?: number;
  mode?: string | null;
  stages_completed?: string[];
}

export interface PipelineHistoryResponse {
  runs: PipelineRun[];
  total: number;
}

export interface PipelineResultResponse {
  run_id: string;
  status: PipelineStatus;
  success: boolean;
  duration_seconds: number;
  stages_completed: string[];
  jobs_scraped: number;
  jobs_applied: number;
  stage_results: Record<string, Record<string, unknown>>;
  started_at: string;
  completed_at: string;
}

// ── Jobs ──────────────────────────────────────────────────────────────────────

export interface SalaryRange {
  min_amount?: number | null;
  max_amount?: number | null;
  currency: string;
  period: string;
  is_estimated: boolean;
}

export interface JobSkill {
  name: string;
  category?: SkillCategory | null;
  proficiency?: ProficiencyLevel | null;
  is_required: boolean;
}

export interface JobRequirement {
  category?: string | null;
  text: string;
  is_required: boolean;
  years_of_experience?: number | null;
}

export interface JobListing {
  job_id: string;
  title: string;
  company: string;
  location?: string | null;
  description?: string | null;
  source: string;
  source_url?: string | null;
  work_mode?: WorkMode;
  is_remote: boolean;
  already_applied?: boolean;
  apply_method?: "easy_apply" | "external_site" | "already_applied" | null;
  job_type?: JobType | string | null;
  experience_level?: ExperienceLevel | string | null;
  salary_range?: SalaryRange | string | null;
  skills: JobSkill[];
  requirements?: JobRequirement[];
  posted_date?: string | null;
  scraped_at?: string | null;
  last_seen_at?: string | null;
  application_deadline?: string | null;
  listing_status?: "active" | "expired";
  scraped_today?: boolean;
  days_since_posted?: number | null;
  /** Minimum years of experience that the posting text states. */
  required_years?: number | null;
  /** Maximum years when the posting text states a range. */
  required_years_max?: number | null;
  /** True when the posting says that fresh graduates are welcome. */
  fresh_grad_friendly?: boolean;
  /** Days since the first posting (a repost does not reset it). */
  open_days?: number | null;
  /** Times the employer reposted the job, when the source says. */
  repost_count?: number | null;
  /** True when the job has been open for more than 30 days. */
  possibly_stale?: boolean;
  relevance_score?: number | null;
  scam_score?: number | null;
  classification?: JobClassification | null;
  trust_analysis?: TrustAnalysis | null;
}

export interface JobClassification {
  industry: string;
  role_category: string;
  company_size: string;
  company_stage?: string | null;
  work_pace: string;
  team_structure: string;
  technical_skills: SkillRequirement[];
  soft_skills: SkillRequirement[];
  domain_skills: SkillRequirement[];
  experience_level_confidence: number;
  actual_experience_years?: [number, number] | null;
  management_level?: string | null;
  impact_scope?: string | null;
  classification_confidence: number;
  tags: string[];
  red_flags: string[];
}

export interface SkillRequirement {
  name: string;
  category: string;
  proficiency: string;
  is_required: boolean;
  confidence: number;
}

export type TrustTier =
  "legitimate" | "low_risk" | "moderate_risk" | "suspicious" | "likely_scam";

export interface TrustAnalysis {
  tier: TrustTier;
  tier_display: string;
  confidence: number;
  risk_score: number;
  is_scam: boolean;
  category_scores: Record<string, number>;
  indicators: string[];
  reasons: string[];
  llm_summary?: string | null;
  llm_indicators?: string[];
}

export interface JobSearchResponse {
  total: number;
  jobs: JobListing[];
}

export interface DiscoverShortlistResponse {
  run_id: string | null;
  mode: string | null;
  created_at: string | null;
  keywords: string[];
  locations: string[];
  jobs_scraped: number;
  total: number;
  jobs: JobListing[];
}

export interface SemanticSearchResult {
  job_id: string;
  title?: string | null;
  company?: string | null;
  location?: string | null;
  similarity_score: number;
  description_snippet: string;
}

export interface SemanticSearchResponse {
  query: string;
  total: number;
  results: SemanticSearchResult[];
}

export interface JobSimilarityResponse {
  job_id: string;
  heuristic_score?: number | null;
  semantic_score?: number | null;
  combined_score?: number | null;
  heuristic_breakdown?: Record<string, number> | null;
  recommendation?: string | null;
  reasoning?: string | null;
}

export type CoverLetterIssue =
  | "missing_company"
  | "missing_job_title"
  | "missing_contact_info"
  | "too_short"
  | "too_long"
  | "generic_opening"
  | "abrupt_opening"
  | "generic_phrasing"
  | "no_call_to_action"
  | "missing_call_to_action"
  | "missing_experience_match"
  | "fabricated_experience"
  | "missing_selected_project"
  | "few_paragraphs"
  | "low_jd_coverage"
  | "ungrounded_claims"
  | "unsupported_overclaim"
  | "project_employer_misattribution"
  | "scope_inflation"
  | "technique_mismatch"
  | "fabricated_technology"
  | "inflated_duration"
  | "inconsistent_metric"
  | "analogical_claim"
  | "unfilled_placeholder"
  | "third_person_voice"
  | "poor_structure"
  | "tone_too_informal"
  | "tone_too_formal"
  | "grammar_errors"
  | "spelling_errors"
  | "poor_formatting";

export type CoverLetterRecommendation = "approve" | "needs_revision" | "reject";

export interface HighlightedExperience {
  name: string;
  reason: string;
}

export interface CoverLetterReviewDetails {
  critique: string;
  rewrite_needed: boolean;
  rewrite_count: number;
  model_used: string;
  error?: string | null;
  /** Reviewer LLM duration in milliseconds, when measured. */
  review_ms?: number | null;
  /** Rewrite LLM duration in milliseconds, when a rewrite ran. */
  rewrite_ms?: number | null;
  /** Reviewer LLM tokens, when measured. */
  review_tokens?: number | null;
  /** Rewrite LLM tokens, when a rewrite ran. */
  rewrite_tokens?: number | null;
}

export interface CoverLetterTiming {
  selection_ms: number;
  generation_ms: number;
  review_ms?: number | null;
  rewrite_ms?: number | null;
  validation_ms: number;
  total_ms: number;
}

/** Aggregated LLM token counts for a cover-letter generate request. */
export interface CoverLetterTokenUsage {
  selection_tokens?: number | null;
  generation_tokens?: number | null;
  review_tokens?: number | null;
  rewrite_tokens?: number | null;
  grounding_rewrite_tokens?: number | null;
  prompt_tokens?: number | null;
  completion_tokens?: number | null;
  total_tokens?: number | null;
}

export interface CoverLetterValidation {
  is_valid: boolean;
  score: number;
  issues: CoverLetterIssue[];
  word_count: number;
  structure_score: number;
  content_score: number;
  tone_score: number;
  recommendation: CoverLetterRecommendation;
  details: Record<string, unknown>;
}

export interface CoverLetter {
  content: string;
  word_count: number;
  model_used: string;
  /** Provider that wrote the letter (ollama, anthropic, gemini). */
  provider_used?: string | null;
  highlighted_experiences: HighlightedExperience[];
  /** Letter style used for generation, when present. */
  style?: string;
  /** Stage timings for the last generate request, when present. */
  timing?: CoverLetterTiming;
  /** LLM token consumption for the last generate request, when present. */
  token_usage?: CoverLetterTokenUsage;
}

export interface CoverLetterResponse {
  success: boolean;
  job_id: string;
  cover_letter: CoverLetter;
  validation: CoverLetterValidation;
  /** Present when company-mission grounding ran or was disabled. */
  mission_context?: {
    status: string;
    brief?: string;
    source_url?: string;
    source_title?: string;
    /** Numbered citation cards (winner + same-domain secondaries, max 3). */
    sources?: Array<{
      index: number;
      url: string;
      title?: string | null;
      domain?: string | null;
      snippet?: string | null;
      kind?: string | null;
    }>;
    skip_reason?: string;
    elapsed_ms?: number;
    paraphrase_method?: string;
    query?: string;
  } | null;
  /** Phase C detected JD application instructions and adherence results. */
  instructions_context?: {
    detected?: {
      why_interest?: {
        min_n: number;
        /** Null for min-only floors such as "minimum 50 words". */
        max_n: number | null;
        unit: string;
        matched_span: string;
      } | null;
      inclusions?: Array<{ kind: string; matched_span: string }>;
    };
    short_answer_mode?: boolean;
    length_ok?: boolean | null;
    length_count?: number | null;
    inclusion_urls?: Record<string, string | null>;
    inclusion_checks?: Array<{
      kind: string;
      url?: string | null;
      present?: boolean | null;
      available_on_profile?: boolean;
    }>;
  } | null;
}

// ── Profile ───────────────────────────────────────────────────────────────────

export interface ContactInfo {
  name?: string;
  email?: string;
  phone?: string | null;
  location?: string | null;
  linkedin_url?: string | null;
  github_url?: string | null;
  portfolio_url?: string | null;
  website_url?: string | null;
}

export interface Certification {
  name: string;
  issuer: string;
  issue_date?: string | null;
  expiration_date?: string | null;
  credential_id?: string | null;
}

export interface ProfileSkill {
  name: string;
  category: SkillCategory;
  proficiency?: ProficiencyLevel | null;
  years_of_experience?: number | null;
}

export interface WorkExperience {
  title: string;
  company: string;
  location?: string | null;
  start_date?: string | null;
  end_date?: string | null;
  current: boolean;
  description?: string | null;
  highlights: string[];
  technologies: string[];
}

export interface Education {
  degree: string;
  field_of_study?: string | null;
  institution: string;
  graduation_date?: string | null;
  gpa?: number | null;
  honors: string[];
  coursework?: string[];
}

export interface Project {
  name: string;
  description?: string | null;
  technologies: string[];
  url?: string | null;
  start_date?: string | null;
  end_date?: string | null;
  highlights: string[];
  role?: string | null;
}

export interface ApprenticeshipContract {
  field: string;
  duration_months?: number | null;
  employer?: string | null;
  start_date?: string | null;
  end_date?: string | null;
  is_active: boolean;
}

export interface TargetJob {
  keywords: string[];
  locations: string[];
  experience_levels: ExperienceLevel[];
  remote_preference: boolean;
  constraint_mode: "boost" | "filter";
  /** When true, preference filtering drops internship listings. */
  exclude_internships?: boolean;
}

/** Flat payload accepted by PUT /profile for job-hunt targets. */
export interface ProfileTargetsUpdate {
  target_keywords?: string[];
  target_locations?: string[];
  target_experience?: ExperienceLevel[];
  remote_preference?: boolean;
  constraint_mode?: "boost" | "filter";
  exclude_internships?: boolean;
}

export interface UserProfile {
  contact_info: ContactInfo;
  summary?: string | null;
  core_skills?: string[];
  target_job: TargetJob;
  apprenticeship?: ApprenticeshipContract | null;
  skills: ProfileSkill[];
  work_experience: WorkExperience[];
  education: Education[];
  projects: Project[];
  certifications?: Certification[];
  languages?: string[];
  years_of_experience?: number | null;
  // Application-specific fields
  visa_status?: VisaStatus | null;
  visa_expiration_date?: string | null;
  salary_expectation_min?: number | null;
  salary_expectation_max?: number | null;
  salary_currency?: string;
  notice_period_weeks?: number | null;
  willing_to_relocate?: boolean;
  preferred_work_locations?: string[];
  // Source-CV metadata (populated by GET /profile; absent from /profile/export)
  profile_id?: string;
  resume_path?: string;
  original_filename?: string | null;
  created_at?: string;
  updated_at?: string;
  /** Last resume parse run (duration, datetime, model). */
  resume_parse?: ResumeParseInfo | null;
}

/** Metadata recorded when a resume was last parsed into this profile. */
export interface ResumeParseInfo {
  parsed_at?: string;
  duration_ms?: number;
  model?: string;
  provider?: string | null;
  method?: "llm" | "rule_based" | string;
}

export type VisaStatus =
  | "citizen"
  | "permanent_resident"
  | "h1b"
  | "other_visa"
  | "need_sponsorship"
  | "student_visa"
  | "not_specified";

// ── Applications ──────────────────────────────────────────────────────────────

export interface CustomStatus {
  status_id: string;
  name: string;
  description: string;
  color: string;
  icon?: string | null;
  is_active: boolean;
  created_at: string;
  usage_count: number;
}

export interface ApplicationSummary {
  application_id: string;
  job_title: string;
  company: string;
  applied_date?: string | null;
  current_status: string;
  custom_status?: CustomStatus | null;
  is_bookmarked: boolean;
  is_hidden: boolean;
  days_since_application?: number | null;
  source_url?: string | null;
  listing_status?: "active" | "expired" | null;
  has_job_description?: boolean;
  previous_status?: string | null;
  application_method?: string | null;
}

export interface ApplicationDetail extends ApplicationSummary {
  external_application_details?: Record<string, unknown> | null;
  final_outcome?: string | null;
  interviews: Array<Record<string, unknown>>;
  offer?: Record<string, unknown> | null;
  timeline_notes: Array<Record<string, string>>;
  metadata: Record<string, unknown>;
}

export interface DashboardSummary {
  total_applications: number;
  bookmarked: number;
  hidden: number;
  external: number;
  expired?: number;
  by_status: Record<string, number>;
}

export interface ApplicationDashboardResponse {
  applications: ApplicationSummary[];
  summary: DashboardSummary;
  custom_statuses: CustomStatus[];
  filters_applied: Record<string, unknown>;
}

// ── Metrics ───────────────────────────────────────────────────────────────────

export interface CostLastRun {
  run_id: string;
  end_time?: string | null;
  calls: number;
  total_tokens: number;
  prompt_tokens?: number;
  completion_tokens?: number;
}

export interface CostMetrics {
  total_usd: number | null;
  per_application: number | null;
  total_calls: number;
  local_usage_percent: number;
  prompt_tokens: number;
  completion_tokens: number;
  total_tokens: number;
  estimated_counts: number;
  last_run?: CostLastRun | null;
}

export interface OutcomeMetrics {
  total_applications: number;
  /** Fraction of applications that reached screening (0–1). */
  screening_rate: number;
  /** Fraction of applications that received an offer (0–1). */
  offer_rate: number;
  /** Fraction of applications that were accepted (0–1). */
  acceptance_rate: number;
}

export interface HealthMetrics {
  status: string;
  healthy: number;
  degraded: number;
  unhealthy: number;
}

export interface LLMCall {
  task_type: string;
  provider: string;
  model: string;
  cost_usd: number | null;
  timestamp: string;
  prompt_tokens?: number;
  completion_tokens?: number;
  total_tokens?: number;
  tokens_estimated?: boolean;
  cache_hit?: boolean;
  fallback?: boolean;
  error?: boolean;
}

export interface MetricsSummaryResponse {
  cost: CostMetrics;
  outcomes: OutcomeMetrics;
  health: HealthMetrics;
  recent_calls: LLMCall[];
}

// ── Settings ──────────────────────────────────────────────────────────────────

export interface ModelRouting {
  task_type?: string;
  primary_provider: string;
  primary_model: string;
  fallback_provider?: string | null;
  fallback_model?: string | null;
}

export interface ApiConfig {
  /** Present only when the user is saving a new key; never returned by GET. */
  anthropic_api_key?: string | null;
  /** Present only when the user is saving a new key; never returned by GET. */
  gemini_api_key?: string | null;
  /** True when an Anthropic key is stored (GET responses). */
  has_anthropic_key?: boolean;
  /** True when a Gemini key is stored (GET responses). */
  has_gemini_key?: boolean;
  /** Cloud provider used when local Ollama fails (``none`` = local only). */
  cloud_fallback_provider?: "none" | "anthropic" | "gemini";
  ollama_host: string;
}

export interface ModelParams {
  temperature: number;
  max_tokens: number;
  top_p: number;
}

/** Result of the company site search for one job (company-site-apply, S1). */
export interface CompanySiteResult {
  /** exact (posting), careers (careers page), none, or disabled (setting off). */
  level: "exact" | "careers" | "none" | "disabled";
  url: string | null;
  page_title?: string | null;
  evidence: string[];
  checked_at: string;
  query: string;
  cached: boolean;
}

/** One generated application file of a job (apply pack, S2). */
export interface ApplicationFile {
  kind: "cv_pdf" | "cv_docx" | "cover_letter";
  label: string;
  filename: string;
  available: boolean;
  /** API path below the proxy prefix, for example /jobs/<id>/application-files/cv_pdf. */
  download_path: string;
}

export interface ApplicationFilesResponse {
  files: ApplicationFile[];
}

export interface CostLimits {
  max_api_cost_per_run: number;
  enable_cache: boolean;
  cache_ttl: number;
  enable_jd_llm_extract?: boolean;
  enable_company_mission?: boolean;
  enable_company_site_search?: boolean;
  enable_prompt_cache?: boolean;
  ollama_keep_alive?: string | null;
  /** Unload other Ollama models before each call (default on). */
  ollama_one_model_at_a_time?: boolean;
}

/** One company name or careers link in Settings. */
export interface CompanySiteTargetEntry {
  text: string;
  kind?: "name" | "url";
  status?: "waiting" | "found" | "not_found" | "unsupported";
  provider?: string | null;
  slug?: string | null;
  message?: string | null;
  /** Host index for the next discovery search when status is waiting. */
  next_host_index?: number;
}

/** Job-source switches. Missing on older settings replies. */
export interface SourceSettings {
  company_sites_enabled?: boolean;
  company_site_targets?: CompanySiteTargetEntry[];
}

export interface AppSettings {
  routing: Record<string, ModelRouting>;
  api_config: ApiConfig;
  model_params: ModelParams;
  cost_limits: CostLimits;
  hardware?: HardwareSettings;
  /** Absent on an older backend, the E2E mock, and the demo. */
  sources?: SourceSettings;
  updated_at?: string;
  version?: string;
}

export interface AvailableModelsResponse {
  ollama?: string[];
  ollama_installed?: string[];
  anthropic?: string[];
  gemini?: string[];
  recommended?: {
    small: string;
    large: string;
  };
  [provider: string]: string[] | { small: string; large: string } | undefined;
}

/** One installed model from ``GET /api/settings/ollama/models``. */
export interface OllamaInstalledModel {
  name: string;
  size: number;
  modified_at?: string | null;
  parameter_size?: string | null;
  /** Quantization of the file, such as ``Q4_K_M`` (Step 6). */
  quantization?: string | null;
  /** True when routing or RAG embedding uses it (delete is refused). */
  in_use: boolean;
}

/** Response of ``GET /api/settings/ollama/models``. */
export interface OllamaModelList {
  host: string;
  reachable: boolean;
  error?: string;
  models: OllamaInstalledModel[];
  in_use: string[];
}

/** Minimum level filter accepted by ``GET /api/logs``. */
export type LogLevel = "INFO" | "WARNING" | "ERROR" | "CRITICAL";

/** One redacted record from the API log buffer. */
export interface LogRecord {
  seq: number;
  timestamp: string;
  level: LogLevel | "DEBUG";
  logger: string;
  message: string;
}

/** Response of ``GET /api/logs``. */
export interface LogsResponse {
  records: LogRecord[];
  latest_seq: number;
  capacity: number;
  loggers: string[];
}

/** One fixture result in a cover-letter model compare. */
export interface CompareCaseResult {
  case_id: string;
  score: number;
  is_valid: boolean;
  elapsed_ms: number;
  word_count: number;
  preview: string;
}

/** Per-model results in a cover-letter model compare. */
export interface CompareModelReport {
  model: string;
  mean_score: number | null;
  cases: CompareCaseResult[];
}

/** Saved cover-letter model compare report. */
export interface CompareReport {
  generated_at: string;
  winner: string | null;
  reports: CompareModelReport[];
  mlflow?: { run_id: string; experiment_id: string; ui_url: string } | null;
}

/** Response of ``GET /api/evaluation/cover-letter-compare/status``. */
export interface CompareState {
  status: "idle" | "running" | "completed" | "failed";
  models?: string[];
  current_model?: string | null;
  current_case?: string | null;
  done?: number;
  total?: number | null;
  error?: string | null;
  report?: CompareReport;
}

/** Response of ``GET /api/settings/ollama/pull/status``. */
export interface OllamaPullState {
  status: "idle" | "pulling" | "success" | "error";
  model?: string;
  message?: string;
  completed?: number;
  total?: number;
  started_at?: string;
  finished_at?: string | null;
  error?: string | null;
}

// ── Hardware fit (Step 6) ─────────────────────────────────────────────────────

/** Hardware fit settings. */
export interface HardwareSettings {
  /** Share of the total GPU memory that a local model may use (30 to 100). */
  vram_headroom_percent: number;
}

/** Fit of a model against the safety budget of GPU memory. */
export type FitLabel = "fits" | "over_budget" | "too_large" | "unknown";

/** Where the memory need of a model comes from. */
export type FitSource = "llmfit_plan" | "rough_estimate" | "none";

/** Hardware that llmfit detected. */
export interface HardwareProfile {
  has_gpu: boolean;
  gpu_name?: string | null;
  gpu_vram_gb?: number | null;
  backend?: string | null;
  total_ram_gb: number;
  available_ram_gb?: number | null;
  cpu_name?: string | null;
  cpu_cores?: number | null;
}

/** Fit of one installed Ollama model. */
export interface InstalledFit {
  name: string;
  quantization?: string | null;
  need_gb?: number | null;
  label: FitLabel;
  source: FitSource;
}

/** A model that is not installed and fits the budget. */
export interface ModelSuggestion {
  ollama_name: string;
  category?: string | null;
  params_b?: number | null;
  memory_required_gb: number;
  estimated_tps?: number | null;
  score: number;
  license?: string | null;
}

/** ``GET /api/hardware/fit`` response. */
export interface HardwareFitReport {
  available: boolean;
  reason?: string | null;
  install_hint?: string | null;
  llmfit_version?: string | null;
  hardware?: HardwareProfile | null;
  headroom_percent: number;
  budget_gb: number;
  ollama_reachable: boolean;
  installed: InstalledFit[];
  suggestions: ModelSuggestion[];
}

/** ``details`` of the 409 answer when a pull is over the budget. */
export interface OverBudgetDetails {
  code: "over_budget";
  tag: string;
  quantization: string;
  label: FitLabel;
  need_gb?: number | null;
  budget_gb: number;
  total_vram_gb?: number | null;
  headroom_percent: number;
}

// ── Resume Analysis ───────────────────────────────────────────────────────────

export interface SkillAssessment {
  skill_name: string;
  proficiency_level: string;
  years_experience?: number | null;
  is_industry_relevant: boolean;
  improvement_suggestions: string[];
}

export interface ExperienceInsight {
  company: string;
  title: string;
  period: string;
  strengths: string[];
  gaps: string[];
  achievements_to_highlight: string[];
}

export interface ProjectInsight {
  name: string;
  technologies: string[];
  impact_score: number;
  strengths: string[];
  improvements: string[];
}

export interface ResumeAnalysis {
  analyzed_at: string;
  analysis_type: "general" | "job_specific";
  overall_score: number;
  summary: string;
  key_strengths: string[];
  key_improvements: string[];
  skills_assessment: SkillAssessment[];
  experience_insights: ExperienceInsight[];
  project_insights: ProjectInsight[];
  resume_improvements: string[];
  skill_gaps: string[];
  next_steps: string[];
  target_alignment_score?: number | null;
  competitive_advantages: string[];
  competitive_gaps: string[];
  competitive_edge: string;
}

// ── Assessment ─────────────────────────────────────────────────────────────────

export type AssessmentMode = "job_targeted" | "skill_based";
export type QuestionType =
  "conceptual" | "scenario" | "coding" | "system_design";
export type AnswerFormat = "freeform" | "multiple_choice";
export type DifficultyLevel =
  "beginner" | "intermediate" | "advanced" | "expert";
export type SessionStatus = "in_progress" | "completed" | "abandoned";

export interface MultipleChoiceOption {
  label: string;
  text: string;
  is_correct?: boolean;
}

export interface AssessmentQuestion {
  question_id: string;
  question_type: QuestionType;
  answer_format: AnswerFormat;
  difficulty: DifficultyLevel;
  topic: string;
  question_text: string;
  options: MultipleChoiceOption[];
  time_limit_seconds?: number | null;
  order_index: number;
}

export interface QuestionScore {
  question_id: string;
  score: number;
  is_correct?: boolean | null;
  feedback: string;
  strengths: string[];
  improvements: string[];
  model_answer: string;
}

export interface AssessmentSession {
  session_id: string;
  mode: AssessmentMode;
  status: SessionStatus;
  difficulty: DifficultyLevel;
  target_job_ids: string[];
  target_skills: string[];
  questions: AssessmentQuestion[];
  answers: Array<{
    question_id: string;
    selected_option?: string | null;
    freeform_text?: string | null;
    answered_at: string;
    time_taken_seconds?: number | null;
  }>;
  scores: QuestionScore[];
  overall_score: number | null;
  topic_breakdown: Record<string, number>;
  current_difficulty: DifficultyLevel;
  difficulty_history: Array<{
    from: string;
    to: string;
    avg_score: number;
    triggered_at: number;
  }>;
  created_at: string;
  completed_at: string | null;
  question_count: number;
}

export interface ProgressStats {
  total_sessions: number;
  completed_sessions: number;
  average_score: number;
  score_trend: Array<{ date: string; score: number }>;
  strongest_topics: Array<[string, number]>;
  weakest_topics: Array<[string, number]>;
}

// ── DISC Assessment ───────────────────────────────────────────────────────────────

export type DISCTrait = "D" | "I" | "S" | "C";
export type DISCCategory =
  "leadership" | "communication" | "work_style" | "problem_solving";

export interface DISCQuestionOption {
  label: string;
  text: string;
  scores: Record<DISCTrait, number>;
}

export interface DISCQuestion {
  id: string;
  category: DISCCategory;
  question: string;
  options: DISCQuestionOption[];
}

export interface DISCAnswer {
  question_id: string;
  most_like: string;
  least_like: string;
  answered_at?: string;
}

export interface DISCScore {
  trait: DISCTrait;
  raw_score: number;
  percentage: number;
}

export interface DISCJobMatch {
  job_type: string;
  match_score: number;
  description: string;
  ideal_profile: Record<DISCTrait, number>;
}

export interface DISCResult {
  session_id: string;
  answers: DISCAnswer[];
  scores: DISCScore[];
  profile: Record<DISCTrait, number>;
  primary_type: DISCTrait;
  secondary_type?: DISCTrait | null;
  completed_at: string;
  job_matches: DISCJobMatch[];
}

export interface DISCSession {
  session_id: string;
  questions: DISCQuestion[];
}

// ── LinkedIn Profile Analysis ─────────────────────────────────────────────────

export interface LinkedInExperienceEntry {
  title?: string;
  company?: string;
  description?: string;
  dates?: string;
}

export interface LinkedInEducationEntry {
  school?: string;
  degree?: string;
  field?: string;
  dates?: string;
}

export interface LinkedInProfileInput {
  profile_url?: string | null;
  raw_text?: string | null;
  headline?: string | null;
  summary?: string | null;
  experience_entries?: LinkedInExperienceEntry[];
  education_entries?: LinkedInEducationEntry[];
  skills?: string[];
  industry?: string | null;
  career_goals?: string | null;
  target_roles?: string[];
}

export interface LinkedInPeopleSearchInput {
  keywords?: string | null;
  name?: string | null;
  title?: string | null;
  company?: string | null;
  location?: string | null;
  limit?: number;
}

export interface LinkedInPeopleSearchResult {
  name: string;
  headline: string;
  profile_url: string;
  location?: string | null;
}

export interface LinkedInPeopleSearchResponse {
  query: Record<string, unknown>;
  total: number;
  results: LinkedInPeopleSearchResult[];
}

export interface ProfileSectionScore {
  section_name: string;
  score: number;
  weight: number;
  feedback: string;
}

export interface InboundAttractionInsight {
  category: string;
  observation: string;
  recommendation: string;
  priority: "critical" | "high" | "medium" | "low";
}

export interface LinkedInProfileAnalysis {
  analyzed_at: string;
  overall_score: number;
  summary: string;
  career_stage?: "early_career" | "experienced" | null;
  intern_seeking?: boolean | null;
  career_stage_label?: string | null;
  section_scores: ProfileSectionScore[];
  insights: InboundAttractionInsight[];
  keyword_recommendations: string[];
  action_plan: string[];
  generated_headline_options: string[];
  summary_rewrite_suggestions: string[];
  competitive_edge: string;
  metadata?: Record<string, unknown> | null;
}

// ── Agent Task Store ──────────────────────────────────────────────────────────

export interface TaskSubmissionResponse {
  task_id: string;
  agent: string;
  task_type: string;
  status: string;
}

export interface TaskRecord<T = Record<string, unknown>> {
  task_id: string;
  status: "pending" | "completed" | "failed";
  agent?: string | null;
  task_type?: string | null;
  result?: T | null;
  error?: string | null;
  created_at: string;
  updated_at: string;
}

/** Per-agent status from ``GET /api/agents/status``. */
export interface AgentStatusEntry {
  agent_id: string;
  state: string;
  capabilities: { task_types: string[] };
  performance: {
    tasks_completed: number;
    tasks_failed: number;
    average_execution_time: number;
    success_rate: number;
    last_execution_time: string | null;
    utilization: number;
  };
}

/** Agent system status from ``GET /api/agents/status``. */
export interface AgentSystemStatus {
  coordinator_running: boolean;
  communication_healthy: boolean;
  registered_agents: number;
  active_pipelines: number;
  completed_pipelines: number;
  agent_status: Record<string, AgentStatusEntry>;
}

/** Aggregated metrics from ``GET /api/agents/performance``. */
export interface AgentPerformanceSummary {
  total_tasks_completed: number;
  total_tasks_failed: number;
  average_success_rate: number;
  average_execution_time: number;
  agent_utilization: Record<string, number>;
}

// ── Career Coach ──────────────────────────────────────────────────────────────

export interface CareerAnalysisRequest {
  profile: UserProfile;
  target_jobs?: Record<string, unknown>[];
  /** Free-form role/skill keywords; the backend fuzzy-matches them to target jobs. */
  keywords?: string[];
}

export interface CareerPositioning {
  experience_level: string;
  skill_count: number;
  primary_skills: (string | undefined)[];
  positioning_score: number;
}

export interface CareerTrajectory {
  current_stage: string;
  next_stage: string;
  estimated_timeline: string;
  required_advancements: string[];
}

export interface StrategicRecommendation {
  category: string;
  title: string;
  description: string;
  priority: string;
  actions: string[];
}

export interface CareerAnalysisResult {
  current_positioning: CareerPositioning;
  career_trajectory: CareerTrajectory;
  target_alignment: Record<string, unknown>;
  strategic_recommendations: StrategicRecommendation[];
}

export interface GapAnalysisRequest {
  profile: UserProfile;
  target_jobs?: Record<string, unknown>[];
  /** Free-form role/skill keywords; the backend fuzzy-matches them to target jobs. */
  keywords?: string[];
}

export interface JobGapData {
  missing: string[];
  overlap: string[];
  coverage: number;
  total_required: number;
  total_matched: number;
}

export interface SkillGapRecommendation {
  type: string;
  skill: string;
  severity: string;
  job: string;
  resources: Record<string, unknown>[];
}

export interface GapAnalysisResult {
  skills_gap: Record<string, JobGapData>;
  experience_gap: Record<string, unknown>;
  education_gap: Record<string, unknown>;
  recommendations: SkillGapRecommendation[];
}

export interface UpskillingRoadmapRequest {
  /** Precomputed gap analysis. Optional when keywords/target_jobs are given. */
  gap_analysis?: GapAnalysisResult | null;
  profile?: UserProfile | null;
  target_jobs?: Record<string, unknown>[];
  /** Free-form role/skill keywords; the backend fuzzy-matches and derives gaps. */
  keywords?: string[];
}

export interface PrioritizedSkill {
  skill: string;
  priority: string;
  reason: string;
}

export interface LearningPathMilestone {
  week: number;
  milestone: string;
}

export interface LearningPath {
  skill_name: string;
  current_level: string;
  target_level: string;
  estimated_weeks: number;
  difficulty: string;
  resources: Record<string, unknown>[];
  milestones: LearningPathMilestone[];
  prerequisites: string[];
}

export interface RoadmapTimeline {
  total_weeks: number;
  phases: Record<string, unknown>[];
}

export interface UpskillingRoadmapResult {
  priority_skills: PrioritizedSkill[];
  learning_paths: LearningPath[];
  timeline: RoadmapTimeline;
  resource_recommendations: Record<string, unknown>[];
  milestones: Record<string, unknown>[];
}

export interface CareerGoal {
  goal: string;
  timeline: string;
  actions: string[];
}

export interface CareerGoalsRequest {
  profile: UserProfile;
}

export interface CareerGoalsResult {
  short_term_goals: CareerGoal[];
  medium_term_goals: CareerGoal[];
  long_term_goals: CareerGoal[];
  smart_goals: CareerGoal[];
}
