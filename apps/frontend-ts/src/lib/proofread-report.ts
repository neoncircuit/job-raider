/** Plain-text proofread report formatting. */

import { issueLabel, recommendationLabel } from "@/lib/proofread-labels";
import type { CoverLetterValidation } from "@/lib/types/api";

interface FindingItem {
  sentence?: string;
  words?: string[];
  flags?: string[];
  project?: string;
  employer?: string;
  reason?: string;
}

/**
 * Return a plain-text proofread report from validation state.
 *
 * @param validation - Proofread validation result.
 * @param job - Optional target job title and company.
 * @returns Plain-text report without the cover-letter text.
 */
export function formatProofreadReport(
  validation: CoverLetterValidation,
  job?: { title?: string | null; company?: string | null },
): string {
  const details = (validation.details ?? {}) as Record<string, unknown>;
  const lines: string[] = [];

  lines.push("Proofread Report");
  lines.push(
    `Status: ${recommendationLabel(validation.recommendation)} (${validation.recommendation})`,
  );
  lines.push(`Score: ${validation.score}/100`);
  lines.push(`Structure: ${validation.structure_score}/100`);
  lines.push(`Content: ${validation.content_score}/100`);
  lines.push(`Tone: ${validation.tone_score}/100`);
  lines.push(`Word count: ${validation.word_count}`);
  const paragraphCount = details.paragraph_count;
  if (typeof paragraphCount === "number") {
    lines.push(`Paragraph count: ${paragraphCount}`);
  }
  if (job?.title) lines.push(`Job title: ${job.title}`);
  if (job?.company) lines.push(`Company: ${job.company}`);

  if (validation.issues.length > 0) {
    lines.push("", "Issues:");
    for (const issue of validation.issues) {
      lines.push(`- ${issueLabel(issue)}`);
    }
  }

  const ungrounded = Array.isArray(details.ungrounded_sentences)
    ? (details.ungrounded_sentences as string[])
    : [];
  if (ungrounded.length > 0) {
    lines.push("", "Ungrounded sentences:");
    for (const sentence of ungrounded) lines.push(`- ${sentence}`);
  }

  const unsupported = Array.isArray(details.unsupported_overclaims)
    ? (details.unsupported_overclaims as FindingItem[])
    : [];
  if (unsupported.length > 0) {
    lines.push("", "Unsupported overclaims:");
    for (const item of unsupported) {
      if (item.sentence) lines.push(`- ${item.sentence}`);
      if (item.words?.length) lines.push(`  Words: ${item.words.join(", ")}`);
    }
  }

  const claimOverclaims = Array.isArray(details.claim_overclaims)
    ? (details.claim_overclaims as FindingItem[])
    : [];
  if (claimOverclaims.length > 0) {
    lines.push("", "Scope or technique issues:");
    for (const item of claimOverclaims) {
      if (item.sentence) lines.push(`- ${item.sentence}`);
      if (item.flags?.length) lines.push(`  Flags: ${item.flags.join("; ")}`);
    }
  }

  const fabricated = Array.isArray(details.fabricated_technologies)
    ? (details.fabricated_technologies as string[])
    : [];
  if (fabricated.length > 0) {
    lines.push("", "Fabricated technologies:");
    for (const item of fabricated) lines.push(`- ${item}`);
  }

  const durations = Array.isArray(details.inflated_duration_claims)
    ? (details.inflated_duration_claims as FindingItem[])
    : [];
  if (durations.length > 0) {
    lines.push("", "Duration findings:");
    for (const item of durations) {
      if (item.sentence) lines.push(`- ${item.sentence}`);
      if (item.flags?.length) lines.push(`  Flags: ${item.flags.join("; ")}`);
    }
  }

  const percents = Array.isArray(details.inconsistent_percent_claims)
    ? (details.inconsistent_percent_claims as FindingItem[])
    : [];
  if (percents.length > 0) {
    lines.push("", "Percent findings:");
    for (const item of percents) {
      if (item.sentence) lines.push(`- ${item.sentence}`);
      if (item.flags?.length) lines.push(`  Flags: ${item.flags.join("; ")}`);
    }
  }

  const misattributions = Array.isArray(details.project_employer_misattribution)
    ? (details.project_employer_misattribution as FindingItem[])
    : [];
  if (misattributions.length > 0) {
    lines.push("", "Project placement findings:");
    for (const item of misattributions) {
      if (item.sentence) lines.push(`- ${item.sentence}`);
      if (item.project) lines.push(`  Project: ${item.project}`);
      if (item.employer) lines.push(`  Employer: ${item.employer}`);
      if (item.reason) lines.push(`  Reason: ${item.reason}`);
    }
  }

  const thirdPerson = Array.isArray(details.third_person_sentences)
    ? (details.third_person_sentences as string[])
    : [];
  if (thirdPerson.length > 0) {
    lines.push("", "Third-person sentences:");
    for (const sentence of thirdPerson) lines.push(`- ${sentence}`);
  }

  const groundingPenalty = details.grounding_penalty as
    | {
        capped_penalty?: number;
        soft_ungrounded?: number;
        hard_ungrounded?: number;
        scope_inflation?: number;
        technique_mismatch?: number;
        fabricated_tech?: number;
        inflated_duration?: number;
        inconsistent_metric?: number;
        weights?: {
          soft_ungrounded?: number;
          hard_ungrounded?: number;
          scope_inflation?: number;
          technique_mismatch?: number;
          fabricated_tech?: number;
          inflated_duration?: number;
          inconsistent_metric?: number;
        };
      }
    | null
    | undefined;
  if (
    groundingPenalty != null &&
    typeof groundingPenalty.capped_penalty === "number" &&
    groundingPenalty.capped_penalty > 0
  ) {
    let penaltyLine = `Content score deducted ${groundingPenalty.capped_penalty} by severity`;
    if (groundingPenalty.soft_ungrounded) {
      penaltyLine += ` · ${groundingPenalty.soft_ungrounded} soft (−${groundingPenalty.weights?.soft_ungrounded ?? 3} each)`;
    }
    if (groundingPenalty.hard_ungrounded) {
      penaltyLine += ` · ${groundingPenalty.hard_ungrounded} hard overclaim (−${groundingPenalty.weights?.hard_ungrounded ?? 10} each)`;
    }
    if (groundingPenalty.scope_inflation) {
      penaltyLine += ` · ${groundingPenalty.scope_inflation} scope (−${groundingPenalty.weights?.scope_inflation ?? 12} each)`;
    }
    if (groundingPenalty.technique_mismatch) {
      penaltyLine += ` · ${groundingPenalty.technique_mismatch} technique (−${groundingPenalty.weights?.technique_mismatch ?? 10} each)`;
    }
    if (groundingPenalty.fabricated_tech) {
      penaltyLine += ` · ${groundingPenalty.fabricated_tech} fabricated tech (−${groundingPenalty.weights?.fabricated_tech ?? 10} each)`;
    }
    if (groundingPenalty.inflated_duration) {
      penaltyLine += ` · ${groundingPenalty.inflated_duration} inflated duration (−${groundingPenalty.weights?.inflated_duration ?? 10} each)`;
    }
    if (groundingPenalty.inconsistent_metric) {
      penaltyLine += ` · ${groundingPenalty.inconsistent_metric} inconsistent metric (−${groundingPenalty.weights?.inconsistent_metric ?? 10} each)`;
    }
    penaltyLine +=
      ". Penalties scale by severity (soft wording vs hard overclaims).";
    lines.push("", penaltyLine);
  }

  const llmFeedback = Array.isArray(details.llm_feedback)
    ? (details.llm_feedback as string[])
    : [];
  if (llmFeedback.length > 0) {
    lines.push("", "LLM feedback:");
    for (const feedback of llmFeedback) {
      lines.push(`- ${feedback}`);
    }
  }

  lines.push("", "Checklist:");
  if (typeof details.company_mentioned === "boolean") {
    lines.push(
      `- Company mentioned: ${details.company_mentioned ? "Yes" : "No"}`,
    );
  }
  if (typeof details.job_title_mentioned === "boolean") {
    lines.push(
      `- Role mentioned: ${details.job_title_mentioned ? "Yes" : "No"}`,
    );
  }
  if (typeof details.has_call_to_action === "boolean") {
    lines.push(
      `- Closing: ${details.has_call_to_action ? "Present" : "Missing"}`,
    );
  }
  const projects = Array.isArray(details.referenced_projects)
    ? (details.referenced_projects as string[])
    : [];
  if (projects.length > 0) {
    lines.push(`- Referenced projects: ${projects.join(", ")}`);
  }

  const review = details.review as
    | {
        critique?: string;
        rewrite_needed?: boolean;
        rewrite_count?: number;
        model_used?: string;
      }
    | undefined;
  if (review) {
    lines.push("", "Reviewer feedback:");
    if (review.critique) lines.push(`- ${review.critique}`);
    lines.push(`- Rewrite needed: ${review.rewrite_needed ? "Yes" : "No"}`);
    lines.push(`- Rewrite count: ${review.rewrite_count ?? 0}`);
    if (review.model_used) lines.push(`- Model: ${review.model_used}`);
  }

  return lines.join("\n");
}
