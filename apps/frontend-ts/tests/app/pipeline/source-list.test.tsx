/**
 * Pipeline start form source list while the list loads or fails.
 */

import { beforeEach, describe, expect, it, vi } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";

import PipelinePage from "@/app/pipeline/page";

const mockStart = vi.fn();
const getSources = vi.fn();

vi.mock("@/lib/api/pipeline", () => ({
  pipelineApi: {
    start: (...args: unknown[]) => mockStart(...args),
    getStatus: vi.fn(),
    getHistory: vi.fn().mockResolvedValue({ runs: [] }),
    cancel: vi.fn(),
  },
}));

vi.mock("@/lib/api/jobs", () => ({
  jobsApi: { getSources: () => getSources() },
}));

vi.mock("@/app/providers", () => ({
  useAppState: () => ({ activeRunId: null, setActiveRunId: vi.fn() }),
}));

vi.mock("@/lib/hooks/use-profile-targets", () => ({
  useProfileTargets: () => ({ targets: null, hasKeywords: false }),
}));

vi.mock("sonner", () => ({
  toast: { success: vi.fn(), error: vi.fn() },
}));

/**
 * Render the Pipeline page in a fresh query client.
 *
 * @returns A user-event instance.
 */
function renderPage() {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  });
  render(
    <QueryClientProvider client={client}>
      <PipelinePage />
    </QueryClientProvider>,
  );
  return userEvent.setup();
}

describe("Pipeline source list", () => {
  beforeEach(() => {
    mockStart.mockReset();
    mockStart.mockResolvedValue({ run_id: "run-1234567890" });
    getSources.mockReset();
  });

  it("shows a loading state and lets the backend choose while the list loads", async () => {
    getSources.mockReturnValue(new Promise(() => {}));
    const user = renderPage();

    expect(
      screen.getByRole("combobox", { name: /Loading sources/i }),
    ).toBeDisabled();
    await user.type(screen.getByPlaceholderText(/Python, FastAPI/), "Python");
    await user.click(screen.getByRole("button", { name: /Start Discover/i }));

    await waitFor(() => expect(mockStart).toHaveBeenCalled());
    expect(mockStart.mock.calls[0][0].sources).toBeNull();
  });

  it("explains a failed list and loads it again on Retry", async () => {
    getSources.mockRejectedValueOnce(new Error("503"));
    getSources.mockResolvedValueOnce({
      sources: [
        { id: "linkedin", default: true },
        { id: "jsearch", default: true },
        { id: "mycareersfuture", default: true },
        { id: "jobstreet", default: false },
      ],
    });
    const user = renderPage();

    expect(
      await screen.findByText(/Could not load the source list/i),
    ).toBeInTheDocument();
    expect(
      screen.queryByText(/Using default sources/i),
    ).not.toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /Retry/i }));

    // JobStreet is not a default source, so 3 of the 4 sources are selected.
    expect(
      await screen.findByRole("combobox", { name: /3 selected/i }),
    ).toBeInTheDocument();
  });
});
