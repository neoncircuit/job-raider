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
    grounding_penalty: {
      capped_penalty: 13,
      soft_ungrounded: 1,
      hard_ungrounded: 1,
      scope_inflation: 0,
      technique_mismatch: 0,
      fabricated_tech: 1,
      inflated_duration: 1,
      inconsistent_metric: 1,
      weights: {
        soft_ungrounded: 3,
        hard_ungrounded: 10,
        scope_inflation: 12,
        technique_mismatch: 10,
        fabricated_tech: 10,
        inflated_duration: 10,
        inconsistent_metric: 10,
      },
    },
    llm_feedback: [
      "Add a concrete project result.",
      "Keep the closing specific.",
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

    expect(report).toContain("Status: Major issues (reject)");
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
    expect(report).toContain("Content score deducted 13");
    expect(report).toContain("LLM feedback:");
    expect(report).toContain("Add a concrete project result.");
    expect(report).toContain("Keep the closing specific.");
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
        grounding_penalty: null,
        llm_feedback: [],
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
    expect(report).not.toContain("Content score deducted");
    expect(report).not.toContain("LLM feedback");
    expect(report).not.toContain("Reviewer feedback");
  });

  it("labels the third-person issue and lists its sentences", () => {
    const report = formatProofreadReport({
      ...validation,
      issues: ["third_person_voice"],
      details: {
        ...validation.details,
        third_person_sentences: ["Alex Example built three services."],
      },
    });

    expect(report).toContain("- Letter not in first person");
    expect(report).toContain("Third-person sentences:");
    expect(report).toContain("- Alex Example built three services.");
  });

  it("omits the third-person group when it is empty", () => {
    const report = formatProofreadReport({
      ...validation,
      details: { ...validation.details, third_person_sentences: [] },
    });

    expect(report).not.toContain("Third-person sentences");
  });

  it("does not include the letter text", () => {
    const report = formatProofreadReport(validation);
    expect(report).not.toContain("Made-up letter body must stay private");
  });
});
