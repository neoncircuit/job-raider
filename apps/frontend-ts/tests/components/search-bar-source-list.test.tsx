/**
 * SearchBar source list while the list loads or fails.
 *
 * The source list comes from the backend. While it loads, or after it fails,
 * the bar must not show a built-in list as if it were real, and must not lock
 * the selection to that list (the bug: MyCareersFuture and JobStreet were
 * hidden after a slow backend start).
 */

import { beforeEach, describe, expect, it, vi } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";

import { SearchBar } from "@/components/jobs/search-bar";

const getSources = vi.fn();

vi.mock("@/lib/api/jobs", () => ({
  jobsApi: { getSources: () => getSources() },
}));

vi.mock("@/lib/hooks/use-profile-targets", () => ({
  useProfileTargets: () => ({
    targets: null,
    hasKeywords: false,
    isLoading: false,
    isError: false,
  }),
}));

vi.mock("sonner", () => ({
  toast: { success: vi.fn(), error: vi.fn() },
}));

const ALL = ["linkedin", "jsearch", "mycareersfuture", "jobstreet"];

/**
 * Render the search bar in a fresh query client.
 *
 * @returns The callbacks and a user-event instance.
 */
function renderBar() {
  const onSearch = vi.fn();
  const onGoogleSearch = vi.fn();
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  render(
    <QueryClientProvider client={client}>
      <SearchBar onSearch={onSearch} onGoogleSearch={onGoogleSearch} />
    </QueryClientProvider>,
  );
  return { onSearch, onGoogleSearch, user: userEvent.setup() };
}

describe("SearchBar source list", () => {
  it("keeps the no-keywords hint with a Profile link", () => {
    getSources.mockResolvedValue({ sources: [] });
    renderBar();
    expect(screen.getByText(/Set keywords on/i)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Profile" })).toHaveAttribute(
      "href",
      "/profile",
    );
  });

  beforeEach(() => {
    getSources.mockReset();
  });

  it("shows a loading state, not a built-in list, while the list loads", async () => {
    getSources.mockReturnValue(new Promise(() => {}));
    const { user } = renderBar();

    expect(
      screen.getByRole("combobox", { name: /Loading sources/i }),
    ).toBeDisabled();

    await user.type(screen.getByLabelText("Keywords"), "Python");
    expect(screen.queryByText("No sources")).not.toBeInTheDocument();
  });

  it("lets the backend choose the sources when a search starts before the list loads", async () => {
    getSources.mockReturnValue(new Promise(() => {}));
    const { onSearch, onGoogleSearch, user } = renderBar();

    await user.type(screen.getByLabelText("Keywords"), "Python");
    await user.click(screen.getByRole("button", { name: /^Search$/i }));

    expect(onGoogleSearch).not.toHaveBeenCalled();
    expect(onSearch).toHaveBeenCalledTimes(1);
    expect(onSearch.mock.calls[0][0].sources).toBeUndefined();
  });

  it("selects every source once a slow list arrives", async () => {
    let resolve: (value: { sources: string[] }) => void = () => {};
    getSources.mockReturnValue(
      new Promise((r) => {
        resolve = r;
      }),
    );
    const { onSearch, user } = renderBar();

    resolve({ sources: ALL });
    await screen.findByRole("combobox", { name: /All sources/i });
    await user.type(screen.getByLabelText("Keywords"), "Python");
    await user.click(screen.getByRole("button", { name: /^Search$/i }));

    expect(onSearch.mock.calls[0][0].sources).toEqual(ALL);
  });

  it("treats a reply without a source list as a failed load", async () => {
    getSources.mockResolvedValue({});
    renderBar();

    expect(
      await screen.findByText(/Could not load the source list/i),
    ).toBeInTheDocument();
    expect(screen.queryByText("No sources")).not.toBeInTheDocument();
  });

  it("explains a failed list and loads it again on Retry", async () => {
    getSources.mockRejectedValueOnce(new Error("503"));
    getSources.mockResolvedValueOnce({ sources: ALL });
    const { user } = renderBar();

    expect(
      await screen.findByText(/Could not load the source list/i),
    ).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /Retry/i }));

    await waitFor(() =>
      expect(
        screen.getByRole("combobox", { name: /All sources/i }),
      ).toBeInTheDocument(),
    );
    expect(getSources).toHaveBeenCalledTimes(2);
  });
});
