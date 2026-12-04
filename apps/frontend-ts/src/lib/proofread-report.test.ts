import { describe, expect, it } from "vitest";

import { formatProofreadReport } from "./proofread-report";
import type { CoverLetterValidation } from "./types/api";

const validation: CoverLetterValidation = {
  is_valid: false,
  score: 55,
  issues: [
    "unsupported_overclaim",
    "project_employer_misattribution",
    "fabricated_technology",
  ],
  word_count: 120,
  structure_score: 80,
  content_score: 50,
  tone_score: 70,
  recommendation: "reject",
  details: {
    paragraph_count: 4,
    company_mentioned: true,
    job_title_mentioned: false,
    has_call_to_action: true,
    referenced_projects: ["Project Atlas"],
    ungrounded_sentences: ["A weakly grounded sentence."],
    unsupported_overclaims: [
      {
        sentence: "I deployed models into production.",
        words: ["deployed", "production"],
      },
    ],
    claim_overclaims: [
      { sentence: "I led the platform team.", flags: ["Scope inflation"] },
    ],
    fabricated_technologies: ["TensorFlow"],
    inflated_duration_claims: [
      { sentence: "I worked for eight years.", flags: ["Duration exceeds CV"] },
    ],
    inconsistent_percent_claims: [
      { sentence: "Accuracy rose 30 percent.", flags: ["Metric mismatch"] },
    ],
    project_employer_misattribution: [
      {
        sentence: "At Acme Securities, I built Project Atlas.",
        project: "Project Atlas",
        employer: "Acme Securities",
        reason: "The project text does not name Acme Securities.",
      },
    ],
    review: {
      critique: "Separate Project Atlas from Acme Securities.",
      rewrite_needed: true,
      rewrite_count: 1,
      model_used: "qwen2.5:7b",
    },
  },
};

describe("formatProofreadReport", () => {
  it("formats all groups and omits empty groups", () => {
    const report = formatProofreadReport(validation);

    expect(report).toContain("Status: reject");
    expect(report).toContain("Score: 55/100");
    expect(report).toContain("Structure: 80/100");
    expect(report).toContain("Content: 50/100");
    expect(report).toContain("Tone: 70/100");
    expect(report).toContain("Word count: 120");
    expect(report).toContain("Paragraph count: 4");
    expect(report).toContain("Claim not on your CV");
    expect(report).toContain("I deployed models into production.");
    expect(report).toContain("Words: deployed, production");
    expect(report).toContain("Project: Project Atlas");
    expect(report).toContain("Employer: Acme Securities");
    expect(report).toContain("TensorFlow");
    expect(report).toContain("Reviewer feedback");
    expect(report).not.toContain("Letter text");
  });

  it("omits empty finding groups", () => {
    const report = formatProofreadReport({
      ...validation,
      details: {
        ...validation.details,
        ungrounded_sentences: [],
        unsupported_overclaims: [],
        claim_overclaims: [],
        fabricated_technologies: [],
        inflated_duration_claims: [],
        inconsistent_percent_claims: [],
        project_employer_misattribution: [],
        review: null,
      },
    });

    expect(report).not.toContain("Ungrounded sentences");
    expect(report).not.toContain("Unsupported overclaims");
    expect(report).not.toContain("Scope or technique issues");
    expect(report).not.toContain("Fabricated technologies");
    expect(report).not.toContain("Duration findings");
    expect(report).not.toContain("Percent findings");
    expect(report).not.toContain("Project placement findings");
    expect(report).not.toContain("Reviewer feedback");
  });

  it("does not include the letter text", () => {
    const report = formatProofreadReport(validation);
    expect(report).not.toContain("Made-up letter body must stay private");
  });
});
