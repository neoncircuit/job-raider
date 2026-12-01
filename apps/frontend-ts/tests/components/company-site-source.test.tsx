/**
 * Company career sites as a source: labels, the job card, and Settings.
 *
 * A settings reply with no sources section is the E2E mock and the demo.
 */

import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";

import SettingsPage from "@/app/settings/page";
import { JobDetail } from "@/components/jobs/job-detail";
import { JobListItem } from "@/components/jobs/job-list-item";
import { SourceSelector } from "@/components/jobs/source-selector";
import type { AppSettings, JobListing } from "@/lib/types/api";
import { SOURCE_COLORS, applyOnLabel } from "@/lib/utils/constants";

vi.mock("@/lib/hooks/use-jobs", () => ({
  useTrackCompanySiteApplication: () => ({ mutate: vi.fn(), isPending: false }),
  useClassifyJob: () => ({ mutate: vi.fn(), isPending: false }),
  useAnalyzeTrust: () => ({ mutate: vi.fn(), isPending: false }),
  useGenerateCoverLetter: () => ({ mutate: vi.fn(), isPending: false }),
  useExplainJobFit: () => ({ mutate: vi.fn(), isPending: false }),
  useCachedClassification: () => ({ data: null }),
  useCachedTrustAnalysis: () => ({ data: null }),
  useCachedCoverLetter: () => ({ data: null }),
  useCachedExplainFit: () => ({ data: null }),
}));

vi.mock("sonner", () => ({
  toast: { success: vi.fn(), error: vi.fn() },
}));

const mockGet = vi.fn();
const mockUpdate = vi.fn();

vi.mock("@/lib/api/settings", () => ({
  settingsApi: {
    get: (...args: unknown[]) => mockGet(...args),
    update: (...args: unknown[]) => mockUpdate(...args),
    reset: vi.fn(),
    validate: vi.fn(),
    getModels: vi.fn().mockResolvedValue({
      ollama: ["qwen2.5:3b", "qwen2.5:7b"],
      ollama_installed: ["qwen2.5:3b", "qwen2.5:7b"],
      recommended: { small: "qwen2.5:3b", large: "qwen2.5:7b" },
    }),
    applyOllamaDefaults: vi.fn(),
    deleteApiKey: vi.fn(),
  },
  omitBlankApiKeys: (settings: AppSettings) => settings,
}));

vi.mock("@/components/settings/cinematic-atmosphere-toggle", () => ({
  CinematicAtmosphereToggle: () => null,
}));

vi.mock("@/components/settings/ollama-models-card", () => ({
  OllamaModelsCard: () => null,
}));

const companyJob: JobListing = {
  job_id: "cs-1",
  title: "Python Engineer",
  company: "Acme",
  location: "Singapore",
  description: "Build services",
  source: "company_site",
  source_url: "https://boards.greenhouse.io/acme/jobs/1",
  is_remote: false,
  apply_method: "external_site",
  skills: [],
};

/**
 * Settings payload with no sources section, as the E2E mock and the demo send.
 *
 * @returns AppSettings without sources.
 */
function settingsWithoutSources(): AppSettings {
  return {
    routing: {
      default: {
        primary_provider: "ollama",
        primary_model: "qwen2.5:7b",
        fallback_provider: null,
        fallback_model: null,
      },
    },
    api_config: {
      has_anthropic_key: false,
      has_gemini_key: false,
      cloud_fallback_provider: "none",
      ollama_host: "http://localhost:11434",
    },
    model_params: { temperature: 0.7, max_tokens: 4096, top_p: 0.9 },
    cost_limits: {
      max_api_cost_per_run: 5,
      enable_cache: true,
      cache_ttl: 3600,
    },
  };
}

describe("Company site source labels", () => {
  it("gives company_site a badge color", () => {
    expect(SOURCE_COLORS.company_site).toBeTruthy();
  });

  it("keeps Apply on Job Board for jsearch", () => {
    expect(applyOnLabel("jsearch")).toBe("Apply on Job Board");
  });

  it("shows Company site in the source menu, not the raw id", async () => {
    const user = userEvent.setup();
    render(
      <SourceSelector
        available={["company_site", "linkedin"]}
        selected={["company_site", "linkedin"]}
        onChange={() => undefined}
      />,
    );
    await user.click(screen.getByRole("combobox", { name: /All sources/i }));
    expect(screen.getByText("Company site")).toBeInTheDocument();
    expect(screen.getByText("LinkedIn")).toBeInTheDocument();
    expect(screen.queryByText("company_site")).not.toBeInTheDocument();
  });

  it("shows Company site on the job card", () => {
    render(
      <JobListItem
        job={companyJob}
        isSelected={false}
        isSaved={false}
        isAppliedExternally={false}
        onClick={() => undefined}
        onSave={() => undefined}
      />,
    );
    expect(screen.getByText("Company site")).toBeInTheDocument();
  });

  it("uses Apply on company site and hides Find company site", () => {
    render(
      <JobDetail
        job={companyJob}
        isSaved={false}
        isAppliedExternally={false}
        onSave={() => undefined}
        onApply={() => undefined}
        onMarkAppliedExternally={() => undefined}
      />,
    );
    expect(
      screen.getByRole("link", { name: /Apply on company site/i }),
    ).toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: /Find company site/i }),
    ).not.toBeInTheDocument();
  });
});

describe("Settings company career sites", () => {
  beforeEach(() => {
    mockUpdate.mockImplementation((settings: AppSettings) =>
      Promise.resolve(settings),
    );
  });

  afterEach(() => {
    vi.clearAllMocks();
  });

  it("stays off with no targets when the reply has no sources section", async () => {
    mockGet.mockResolvedValue(settingsWithoutSources());
    const client = new QueryClient({
      defaultOptions: { queries: { retry: false } },
    });
    render(
      <QueryClientProvider client={client}>
        <SettingsPage />
      </QueryClientProvider>,
    );
    const toggle = await screen.findByRole("switch", {
      name: "Company career sites",
    });
    expect(toggle).toHaveAttribute("aria-checked", "false");
    expect(
      screen.queryByText("waiting for the next run"),
    ).not.toBeInTheDocument();
    expect(screen.queryByText("board found")).not.toBeInTheDocument();
  });

  it("shows each target state from the settings reply", async () => {
    const payload = settingsWithoutSources() as AppSettings & {
      sources: {
        company_sites_enabled: boolean;
        company_site_targets: Array<{
          text: string;
          status?: string;
          provider?: string;
          slug?: string;
          message?: string;
        }>;
      };
    };
    payload.sources = {
      company_sites_enabled: true,
      company_site_targets: [
        {
          text: "https://boards.greenhouse.io/acme",
          status: "found",
          provider: "greenhouse",
          slug: "acme",
        },
        { text: "Harbourline", status: "waiting" },
        {
          text: "https://example.com/careers",
          status: "unsupported",
          message: "not a supported job board link",
        },
        { text: "Missing Co", status: "not_found" },
      ],
    };
    mockGet.mockResolvedValue(payload);
    const client = new QueryClient({
      defaultOptions: { queries: { retry: false } },
    });
    render(
      <QueryClientProvider client={client}>
        <SettingsPage />
      </QueryClientProvider>,
    );
    expect(
      await screen.findByText(/board found \(greenhouse acme\)/),
    ).toBeInTheDocument();
    expect(screen.getByText(/waiting for the next run/)).toBeInTheDocument();
    expect(
      screen.getByText(/not a supported job board link/),
    ).toBeInTheDocument();
    expect(screen.getByText(/no board found/)).toBeInTheDocument();
    expect(
      screen.getByRole("switch", { name: "Company career sites" }),
    ).toHaveAttribute("aria-checked", "true");
  });

  it("sends a re-added name without its old status after remove and save", async () => {
    const user = userEvent.setup();
    const payload = settingsWithoutSources();
    payload.sources = {
      company_sites_enabled: true,
      company_site_targets: [
        { text: "Keep Co", status: "found", provider: "lever", slug: "keep" },
        { text: "Missing Co", status: "not_found" },
      ],
    };
    // Act like the server: GET returns the last saved settings.
    let stored: AppSettings = payload;
    mockGet.mockImplementation(() => Promise.resolve(stored));
    mockUpdate.mockImplementation((settings: AppSettings) => {
      stored = settings;
      return Promise.resolve(settings);
    });
    const client = new QueryClient({
      defaultOptions: { queries: { retry: false } },
    });
    render(
      <QueryClientProvider client={client}>
        <SettingsPage />
      </QueryClientProvider>,
    );
    const saveButton = async () =>
      screen.findByRole("button", { name: /Save Settings/i });
    const targets = async () =>
      screen.findByLabelText(
        "Target companies",
      ) as Promise<HTMLTextAreaElement>;

    await user.clear(await targets());
    await user.type(await targets(), "Keep Co");
    await user.click(await saveButton());
    await vi.waitFor(() => expect(mockUpdate).toHaveBeenCalledTimes(1));

    const box = await targets();
    await user.click(box);
    await user.keyboard("{Control>}{End}{/Control}{Enter}Missing Co");
    await user.click(await saveButton());
    await vi.waitFor(() => expect(mockUpdate).toHaveBeenCalledTimes(2));

    const sent = mockUpdate.mock.calls[1][0] as AppSettings;
    const readded = sent.sources?.company_site_targets?.find(
      (row) => row.text === "Missing Co",
    );
    expect(readded).toEqual({ text: "Missing Co" });
  });
});

describe("Settings card split", () => {
  beforeEach(() => {
    mockUpdate.mockImplementation((settings: AppSettings) =>
      Promise.resolve(settings),
    );
  });

  afterEach(() => {
    vi.clearAllMocks();
  });

  function payloadWithTargets(enabled: boolean): AppSettings {
    const base = settingsWithoutSources();
    base.sources = {
      company_sites_enabled: enabled,
      company_site_targets: [
        { text: "Keep Co", status: "found", provider: "lever", slug: "keep" },
        { text: "Missing Co", status: "not_found" },
      ],
    };
    return base;
  }

  async function renderSettings(data: AppSettings) {
    mockGet.mockResolvedValue(data);
    const client = new QueryClient({
      defaultOptions: { queries: { retry: false } },
    });
    render(
      <QueryClientProvider client={client}>
        <SettingsPage />
      </QueryClientProvider>,
    );
    await screen.findByRole("switch", { name: "Company career sites" });
  }

  it("uses two cards: switch card and target companies card", async () => {
    await renderSettings(payloadWithTargets(true));
    expect(screen.getAllByText("Company career sites").length).toBeGreaterThan(
      1,
    );
    expect(screen.getAllByText("Target companies").length).toBeGreaterThan(1);
    expect(screen.getByLabelText("Target companies")).toBeInTheDocument();
  });

  it("locks the list when the switch is off", async () => {
    await renderSettings(payloadWithTargets(false));
    const textarea = screen.getByLabelText(
      "Target companies",
    ) as HTMLTextAreaElement;
    expect(textarea.readOnly).toBe(true);
    expect(textarea).not.toBeDisabled();
    expect(
      screen.getByText("Turn on Company career sites to use target companies."),
    ).toBeInTheDocument();
  });

  it("keeps the target list on save when the switch is off", async () => {
    const user = userEvent.setup();
    const payload = payloadWithTargets(true);
    let stored = payload;
    mockGet.mockImplementation(() => Promise.resolve(stored));
    mockUpdate.mockImplementation((settings: AppSettings) => {
      stored = settings;
      return Promise.resolve(settings);
    });
    const client = new QueryClient({
      defaultOptions: { queries: { retry: false } },
    });
    render(
      <QueryClientProvider client={client}>
        <SettingsPage />
      </QueryClientProvider>,
    );
    const toggle = await screen.findByRole("switch", {
      name: "Company career sites",
    });
    await user.click(toggle);
    await user.click(screen.getByRole("button", { name: /Save Settings/i }));
    await vi.waitFor(() => expect(mockUpdate).toHaveBeenCalledTimes(1));
    const sent = mockUpdate.mock.calls[0][0] as AppSettings;
    expect(sent.sources?.company_sites_enabled).toBe(false);
    expect(sent.sources?.company_site_targets).toEqual(
      payload.sources?.company_site_targets,
    );
  });

  it("saves Search again at once from the saved list, keeping unsaved edits", async () => {
    const user = userEvent.setup();
    const payload = payloadWithTargets(true);
    mockGet.mockResolvedValue(payload);
    // Act like the server: a target sent with no status is stored as waiting.
    mockUpdate.mockImplementation((settings: AppSettings) =>
      Promise.resolve({
        ...settings,
        sources: {
          company_sites_enabled:
            settings.sources?.company_sites_enabled ?? false,
          company_site_targets: (
            settings.sources?.company_site_targets ?? []
          ).map((row) => ({ ...row, status: row.status ?? "waiting" })),
        },
      }),
    );
    const client = new QueryClient({
      defaultOptions: { queries: { retry: false } },
    });
    render(
      <QueryClientProvider client={client}>
        <SettingsPage />
      </QueryClientProvider>,
    );
    const again = await screen.findByRole("button", { name: "Search again" });
    expect(
      screen.getAllByRole("button", { name: "Search again" }),
    ).toHaveLength(1);
    const box = screen.getByLabelText(
      "Target companies",
    ) as HTMLTextAreaElement;
    await user.click(box);
    await user.keyboard("{Control>}{End}{/Control}{Enter}Draft Co");

    await user.click(again);

    await vi.waitFor(() => expect(mockUpdate).toHaveBeenCalledTimes(1));
    const sent = mockUpdate.mock.calls[0][0] as AppSettings;
    const targets = sent.sources?.company_site_targets ?? [];
    expect(targets.find((row) => row.text === "Missing Co")).toEqual({
      text: "Missing Co",
    });
    expect(targets.find((row) => row.text === "Keep Co")?.status).toBe("found");
    expect(targets.some((row) => row.text === "Draft Co")).toBe(false);
    expect(
      await screen.findByText(/Missing Co: waiting for the next run/),
    ).toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: "Search again" }),
    ).not.toBeInTheDocument();
    expect(
      (screen.getByLabelText("Target companies") as HTMLTextAreaElement).value,
    ).toContain("Draft Co");
  });

  it("shows the Company site search scope note", async () => {
    await renderSettings(settingsWithoutSources());
    expect(
      screen.getByText(/Find company site button only/i),
    ).toBeInTheDocument();
    expect(screen.getByText(/does not add jobs/i)).toBeInTheDocument();
  });
});
