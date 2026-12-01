/**
 * Job Raider - JobTargetsEditor tests
 *
 * Covers the experimental profile preference editor save payload.
 */

import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { JobTargetsEditor } from "@/components/job-targets-editor";
import type { TargetJob } from "@/lib/types/api";

const mockUpdate = vi.hoisted(() => vi.fn());
const mockSuggest = vi.hoisted(() => vi.fn());

vi.mock("@/lib/api/profile", () => ({
  profileApi: {
    update: (...args: unknown[]) => mockUpdate(...args),
    suggestTargets: (...args: unknown[]) => mockSuggest(...args),
  },
}));

vi.mock("sonner", () => ({
  toast: { success: vi.fn(), error: vi.fn() },
}));

const targets: TargetJob = {
  keywords: ["AI Engineer"],
  locations: ["Remote"],
  experience_levels: ["Entry Level"],
  remote_preference: false,
  constraint_mode: "boost",
  exclude_internships: false,
};

function renderEditor() {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <QueryClientProvider client={client}>
      <JobTargetsEditor targetJob={targets} />
    </QueryClientProvider>,
  );
}

describe("JobTargetsEditor", () => {
  beforeEach(() => {
    mockUpdate.mockReset();
    mockUpdate.mockResolvedValue({ message: "ok" });
    mockSuggest.mockReset();
    mockSuggest.mockResolvedValue({
      suggestions: ["Software Engineer", "AI Engineer"],
      source: "llm",
    });
  });

  it("renders the experimental helper copy", () => {
    renderEditor();
    expect(screen.getByText(/Optional hunt helper/i)).toBeInTheDocument();
  });

  it("fills keywords from Suggest from CV without saving", async () => {
    const user = userEvent.setup();
    renderEditor();

    await user.click(screen.getByRole("button", { name: /Suggest from CV/i }));
    expect(mockSuggest).toHaveBeenCalledTimes(1);
    expect(mockUpdate).not.toHaveBeenCalled();
    expect(
      await screen.findByDisplayValue("Software Engineer, AI Engineer"),
    ).toBeInTheDocument();
    expect(
      screen.getByText(/Suggested from your CV. Edit, then save./),
    ).toBeInTheDocument();
  });

  it("shows fallback hint when suggest source is fallback", async () => {
    const user = userEvent.setup();
    mockSuggest.mockResolvedValueOnce({
      suggestions: ["Software Engineer"],
      source: "fallback",
    });
    renderEditor();
    await user.click(screen.getByRole("button", { name: /Suggest from CV/i }));
    expect(screen.getByText(/Made from your skills list./)).toBeInTheDocument();
  });

  it("shows an error when suggest fails", async () => {
    const user = userEvent.setup();
    mockSuggest.mockRejectedValueOnce(new Error("offline"));
    renderEditor();
    await user.click(screen.getByRole("button", { name: /Suggest from CV/i }));
    expect(screen.getByRole("alert")).toHaveTextContent(
      /Could not suggest titles/,
    );
  });

  it("saves profile target fields via the flat update API", async () => {
    const user = userEvent.setup();
    renderEditor();

    await user.click(
      screen.getByRole("switch", { name: /Exclude internships/i }),
    );
    await user.click(screen.getByText("Filter (hard)"));
    const input = screen.getByLabelText("Keywords");
    await user.clear(input);
    await user.type(input, "Data Engineer");
    await user.click(screen.getByText("Save job targets"));

    expect(mockUpdate).toHaveBeenCalledWith(
      expect.objectContaining({
        target_keywords: ["Data Engineer"],
        target_locations: ["Remote"],
        target_experience: ["Entry Level"],
        exclude_internships: true,
        constraint_mode: "filter",
      }),
    );
  });
});
