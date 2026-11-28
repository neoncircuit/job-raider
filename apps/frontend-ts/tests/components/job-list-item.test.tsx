/**
 * Tests for the score badge on a job row.
 */

import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { JobListItem } from "@/components/jobs/job-list-item";
import type { JobListing } from "@/lib/types/api";

const job: JobListing = {
  job_id: "job-1",
  title: "Machine Learning Engineer",
  company: "Example Labs",
  location: "Singapore",
  description: "Build machine learning services.",
  source: "other",
  is_remote: false,
  skills: [],
  relevance_score: 80.22549940382058,
};

describe("JobListItem", () => {
  it("shows a whole relevance score", () => {
    render(
      <JobListItem
        job={job}
        isSelected={false}
        isSaved={false}
        isAppliedExternally={false}
        onClick={vi.fn()}
        onSave={vi.fn()}
      />,
    );

    expect(screen.getByText("80/100")).toBeInTheDocument();
  });

  it("shows the required years and the fresh grad label", () => {
    render(
      <JobListItem
        job={{ ...job, required_years: 4, fresh_grad_friendly: true }}
        isSelected={false}
        isSaved={false}
        isAppliedExternally={false}
        onClick={vi.fn()}
        onSave={vi.fn()}
      />,
    );

    expect(screen.getByText("4+ yrs")).toBeInTheDocument();
    expect(screen.getByText("Fresh grad friendly")).toBeInTheDocument();
  });

  it("hides both labels when the job states neither", () => {
    render(
      <JobListItem
        job={{ ...job, required_years: null, fresh_grad_friendly: false }}
        isSelected={false}
        isSaved={false}
        isAppliedExternally={false}
        onClick={vi.fn()}
        onSave={vi.fn()}
      />,
    );

    expect(screen.queryByText(/yrs$/)).not.toBeInTheDocument();
    expect(screen.queryByText("Fresh grad friendly")).not.toBeInTheDocument();
  });

  it("shows the stated range when the posting gives one", () => {
    render(
      <JobListItem
        job={{ ...job, required_years: 1, required_years_max: 5 }}
        isSelected={false}
        isSaved={false}
        isAppliedExternally={false}
        onClick={vi.fn()}
        onSave={vi.fn()}
      />,
    );

    expect(screen.getByText("1-5 yrs")).toBeInTheDocument();
    expect(screen.queryByText("1+ yrs")).not.toBeInTheDocument();
  });

  it("shows the open days and reposts of a possibly stale job", () => {
    render(
      <JobListItem
        job={{
          ...job,
          open_days: 94,
          repost_count: 2,
          possibly_stale: true,
        }}
        isSelected={false}
        isSaved={false}
        isAppliedExternally={false}
        onClick={vi.fn()}
        onSave={vi.fn()}
      />,
    );

    const age = screen.getByText("Open 94 days");
    expect(age).toHaveAttribute(
      "title",
      "Open for 94 days. Old postings are often filled or not active.",
    );
    expect(screen.getByText("Reposted 2x")).toBeInTheDocument();
  });

  it("hides the age label when the job is not stale", () => {
    render(
      <JobListItem
        job={{ ...job, open_days: 12, repost_count: 0, possibly_stale: false }}
        isSelected={false}
        isSaved={false}
        isAppliedExternally={false}
        onClick={vi.fn()}
        onSave={vi.fn()}
      />,
    );

    expect(screen.queryByText(/^Open \d+ days$/)).not.toBeInTheDocument();
    expect(screen.queryByText(/^Reposted/)).not.toBeInTheDocument();
  });

  it("hides both age labels when the values are missing", () => {
    render(
      <JobListItem
        job={job}
        isSelected={false}
        isSaved={false}
        isAppliedExternally={false}
        onClick={vi.fn()}
        onSave={vi.fn()}
      />,
    );

    expect(screen.queryByText(/^Open \d+ days$/)).not.toBeInTheDocument();
    expect(screen.queryByText(/^Reposted/)).not.toBeInTheDocument();
  });
});
