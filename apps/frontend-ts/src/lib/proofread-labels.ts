import type { CoverLetterValidation } from "@/lib/types/api";

/**
 * Return the plain panel label for a proofread issue code.
 *
 * @param issue - Validation issue code.
 * @returns Plain issue label.
 */
export function issueLabel(issue: string): string {
  if (issue === "unsupported_overclaim") {
    return "Claim not on your CV";
  }
  if (issue === "third_person_voice") {
    return "Letter not in first person";
  }
  if (issue === "abrupt_opening") {
    return "Opening does not introduce the role";
  }
  return issue
    .split("_")
    .map((word) => word.charAt(0).toUpperCase() + word.slice(1))
    .join(" ");
}

/** Recommendation labels shared by the panel and plain report. */
export const RECOMMENDATION_LABELS: Record<
  CoverLetterValidation["recommendation"],
  string
> = {
  approve: "Ready to send",
  needs_revision: "Needs revision",
  reject: "Major issues",
};

/**
 * Return the panel recommendation label for a result code.
 *
 * @param recommendation - Validation recommendation code.
 * @returns Panel recommendation label.
 */
export function recommendationLabel(
  recommendation: CoverLetterValidation["recommendation"],
): string {
  return RECOMMENDATION_LABELS[recommendation] ?? "Needs revision";
}
