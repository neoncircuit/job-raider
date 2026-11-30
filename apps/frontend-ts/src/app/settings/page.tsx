"use client";

import { useState } from "react";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { useForm, useWatch } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod/v4";
import { toast } from "sonner";
import { settingsApi } from "@/lib/api/settings";
import type { AppSettings, CompanySiteTargetEntry } from "@/lib/types/api";
import {
  RECOMMENDED_OLLAMA_LARGE,
  RECOMMENDED_OLLAMA_SMALL,
  applyCloudFallbackProvider,
  applyOllamaTierModelsLocally,
  deriveOllamaTierModels,
  normalizeCloudFallbackProvider,
  type CloudFallbackProvider,
} from "@/lib/ollama-tiers";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Switch } from "@/components/ui/switch";
import { Slider } from "@/components/ui/slider";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { PageContainer } from "@/components/layout/PageContainer";
import { PageHeader } from "@/components/layout/PageHeader";
import { QueryErrorBanner } from "@/components/layout/QueryErrorBanner";
import { CinematicAtmosphereToggle } from "@/components/settings/cinematic-atmosphere-toggle";
import { OllamaModelsCard } from "@/components/settings/ollama-models-card";

/**
 * Build a human-readable label for an Ollama model option.
 *
 * @param name - Model tag (e.g. ``qwen2.5:3b``).
 * @param recommended - Recommended tag for this tier.
 * @param installed - Tags currently reported by Ollama.
 * @returns Display label with optional recommended / not-installed suffixes.
 */
function ollamaOptionLabel(
  name: string,
  recommended: string,
  installed: string[],
): string {
  const notes: string[] = [];
  if (name === recommended) notes.push("recommended");
  if (!installed.includes(name)) notes.push("not installed");
  return notes.length > 0 ? `${name} (${notes.join(", ")})` : name;
}

/**
 * The state sentence for one saved target company.
 *
 * @param row - A target from the settings reply.
 * @returns The state text shown under the list.
 */
function companySiteTargetState(row: CompanySiteTargetEntry): string {
  if (row.message) return row.message;
  if (row.status === "unsupported") return "not a supported job board link";
  if (row.status === "not_found") return "no board found";
  if (row.status === "found") {
    if (row.provider && row.slug) {
      return `board found (${row.provider} ${row.slug})`;
    }
    return "board found";
  }
  return "waiting for the next run";
}

// ── Schema ────────────────────────────────────────────────────────────────────

const schema = z.object({
  api_config: z.object({
    anthropic_api_key: z.string().optional(),
    gemini_api_key: z.string().optional(),
    cloud_fallback_provider: z.enum(["none", "anthropic", "gemini"]),
    ollama_host: z.string().min(1, "Required"),
  }),
  model_params: z.object({
    temperature: z.number().min(0).max(2),
    max_tokens: z.number().int().min(1).max(32000),
    top_p: z.number().min(0).max(1),
  }),
  cost_limits: z.object({
    max_api_cost_per_run: z.number().min(0),
    enable_cache: z.boolean(),
    cache_ttl: z.number().int().min(0),
    enable_jd_llm_extract: z.boolean(),
    enable_company_mission: z.boolean(),
    enable_company_site_search: z.boolean(),
    enable_prompt_cache: z.boolean(),
    ollama_keep_alive: z.string().optional(),
    ollama_one_model_at_a_time: z.boolean(),
  }),
  hardware: z.object({
    vram_headroom_percent: z.number().int().min(30).max(100),
  }),
  sources: z.object({
    company_sites_enabled: z.boolean(),
    target_text: z.string(),
  }),
});

type FormValues = z.infer<typeof schema>;

// ── Form ──────────────────────────────────────────────────────────────────────

/**
 * Settings form with API, Ollama model tiers, parameters, and cost limits.
 *
 * Remount only after an action that replaces the form values (Save or Reset).
 * Background refetches update server state such as has_* key flags without
 * discarding fields the user is editing.
 *
 * @param initial - Settings loaded from the API.
 * @param replaceFormValues - Replace the form with settings returned by an
 * action that intentionally saves or resets all values.
 * @returns Configured settings form element.
 */
function SettingsForm({
  initial,
  replaceFormValues,
}: {
  initial: AppSettings;
  replaceFormValues: (settings: AppSettings) => void;
}) {
  const qc = useQueryClient();
  const initialTiers = deriveOllamaTierModels(initial.routing);
  const [routing, setRouting] = useState(initial.routing);
  const [smallModel, setSmallModel] = useState(initialTiers.small);
  const [largeModel, setLargeModel] = useState(initialTiers.large);
  const [modelsDirty, setModelsDirty] = useState(false);
  const [searchAgainNames, setSearchAgainNames] = useState<Set<string>>(
    () => new Set(),
  );
  const [searchAgainDirty, setSearchAgainDirty] = useState(false);

  const {
    register,
    handleSubmit,
    control,
    setValue,
    formState: { errors, isDirty },
  } = useForm<FormValues>({
    resolver: zodResolver(schema),
    defaultValues: {
      api_config: {
        // Keys are never returned by GET; leave blank unless the user types.
        anthropic_api_key: "",
        gemini_api_key: "",
        cloud_fallback_provider: normalizeCloudFallbackProvider(
          initial.api_config.cloud_fallback_provider,
        ),
        ollama_host: initial.api_config.ollama_host,
      },
      model_params: initial.model_params,
      cost_limits: {
        ...initial.cost_limits,
        enable_jd_llm_extract:
          initial.cost_limits.enable_jd_llm_extract ?? false,
        enable_company_mission:
          initial.cost_limits.enable_company_mission ?? false,
        enable_company_site_search:
          initial.cost_limits.enable_company_site_search ?? true,
        enable_prompt_cache: initial.cost_limits.enable_prompt_cache ?? false,
        ollama_keep_alive: initial.cost_limits.ollama_keep_alive ?? "",
        ollama_one_model_at_a_time:
          initial.cost_limits.ollama_one_model_at_a_time ?? true,
      },
      hardware: {
        vram_headroom_percent: initial.hardware?.vram_headroom_percent ?? 75,
      },
      sources: {
        company_sites_enabled: initial.sources?.company_sites_enabled ?? false,
        target_text: (initial.sources?.company_site_targets ?? [])
          .map((row) => row.text)
          .join("\n"),
      },
    },
  });

  const savedTargets = initial.sources?.company_site_targets ?? [];
  const companySitesEnabled = useWatch({
    control,
    name: "sources.company_sites_enabled",
  });

  /**
   * Build the settings body for save and validate.
   *
   * A reply with no sources section stays off and has no targets.
   *
   * @param values - Current form values.
   * @returns Settings for the API.
   */
  const toSavedSettings = (values: FormValues): AppSettings => {
    const lines = values.sources.target_text
      .split("\n")
      .map((line) => line.trim())
      .filter((line) => line.length > 0);
    const company_site_targets = lines.map((text) => {
      if (searchAgainNames.has(text)) {
        return { text };
      }
      const match = savedTargets.find((row) => row.text === text);
      return match ? { ...match, text } : { text };
    });
    const { sources, ...rest } = values;
    return applyOllamaTierModelsLocally(
      {
        ...initial,
        routing,
        ...rest,
        sources: {
          company_sites_enabled: sources.company_sites_enabled,
          company_site_targets,
        },
      },
      smallModel,
      largeModel,
    );
  };

  const { data: models } = useQuery({
    queryKey: ["settings-models"],
    queryFn: settingsApi.getModels,
    staleTime: 30_000,
  });

  const installed = models?.ollama_installed ?? [];
  const recommendedSmall =
    models?.recommended?.small ?? RECOMMENDED_OLLAMA_SMALL;
  const recommendedLarge =
    models?.recommended?.large ?? RECOMMENDED_OLLAMA_LARGE;
  const recommendedInstalled =
    installed.includes(recommendedSmall) &&
    installed.includes(recommendedLarge);

  const ensureOption = (value: string, options: string[]) =>
    value && !options.includes(value) ? [value, ...options] : options;

  // Dropdown lists installed tags only (catalog phantoms like gemma stay out).
  const smallOptions = ensureOption(smallModel, installed);
  const largeOptions = ensureOption(largeModel, installed);

  const applyTier = (small: string, large: string) => {
    const next = applyOllamaTierModelsLocally(
      { ...initial, routing },
      small,
      large,
    );
    setRouting(next.routing);
    setSmallModel(small);
    setLargeModel(large);
    setModelsDirty(true);
  };

  const save = useMutation({
    mutationFn: (values: FormValues) =>
      settingsApi.update(toSavedSettings(values)),
    onSuccess: (settings) => {
      replaceFormValues(settings);
      setSearchAgainNames(new Set());
      setSearchAgainDirty(false);
      qc.invalidateQueries({ queryKey: ["settings"] });
      qc.invalidateQueries({ queryKey: ["settings-models"] });
      qc.invalidateQueries({ queryKey: ["hardware-fit"] });
      setModelsDirty(false);
      toast.success("Settings saved.");
    },
    onError: () => toast.error("Failed to save settings."),
  });

  const reset = useMutation({
    mutationFn: settingsApi.reset,
    onSuccess: (settings) => {
      replaceFormValues(settings);
      qc.invalidateQueries({ queryKey: ["settings"] });
      toast.success("Settings reset to defaults.");
    },
    onError: () => toast.error("Failed to reset settings."),
  });

  const deleteApiKey = useMutation({
    mutationFn: (provider: "anthropic" | "gemini") =>
      settingsApi.deleteApiKey(provider),
    onSuccess: (settings) => {
      qc.setQueryData(["settings"], settings);
      qc.invalidateQueries({ queryKey: ["settings"] });
      toast.success("Saved API key removed.");
    },
    onError: () => toast.error("Failed to remove saved API key."),
  });

  const validate = useMutation({
    mutationFn: (values: FormValues) =>
      settingsApi.validate(toSavedSettings(values)),
    onSuccess: (result) => {
      if (result.valid) {
        toast.success("Settings are valid.");
      } else {
        toast.error(result.errors.join(" | ") || "Validation failed.");
      }
    },
  });

  const temperature = useWatch({ control, name: "model_params.temperature" });
  const topP = useWatch({ control, name: "model_params.top_p" });
  const cacheEnabled = useWatch({ control, name: "cost_limits.enable_cache" });
  const promptCacheEnabled = useWatch({
    control,
    name: "cost_limits.enable_prompt_cache",
  });
  const cloudProvider = useWatch({
    control,
    name: "api_config.cloud_fallback_provider",
  }) as CloudFallbackProvider;

  /**
   * Switch cloud fallback provider and retarget routing fallbacks.
   *
   * @param next - none (local only), Anthropic, or Gemini.
   */
  const setCloudProvider = (next: CloudFallbackProvider) => {
    setValue("api_config.cloud_fallback_provider", next, { shouldDirty: true });
    setRouting(applyCloudFallbackProvider(routing, next));
    setModelsDirty(true);
  };

  return (
    <form onSubmit={handleSubmit((v) => save.mutate(v))} className="space-y-6">
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        {/* Left col — API Config + Cost Limits */}
        <div className="space-y-6">
          <Card>
            <CardHeader>
              <CardTitle className="text-base">API Configuration</CardTitle>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="space-y-1">
                <Label htmlFor="ollama_host">Ollama Host</Label>
                <Input
                  id="ollama_host"
                  placeholder="host.docker.internal:11434"
                  {...register("api_config.ollama_host")}
                />
                {errors.api_config?.ollama_host && (
                  <p className="text-xs text-red-500">
                    {errors.api_config.ollama_host.message}
                  </p>
                )}
                <p className="text-xs text-muted-foreground">
                  Host Ollama from a Docker backend:{" "}
                  <span className="font-mono">host.docker.internal:11434</span>.
                  Native backend (venv / WSL, no Docker API):{" "}
                  <span className="font-mono">localhost:11434</span>.
                </p>
              </div>
              <div className="space-y-1">
                <Label htmlFor="cloud_provider">Cloud fallback provider</Label>
                <Select
                  value={cloudProvider}
                  onValueChange={(value) => {
                    if (
                      value === "none" ||
                      value === "anthropic" ||
                      value === "gemini"
                    ) {
                      setCloudProvider(value);
                    }
                  }}
                >
                  <SelectTrigger
                    id="cloud_provider"
                    className="w-full bg-background dark:bg-input/30"
                  >
                    <SelectValue placeholder="Select provider" />
                  </SelectTrigger>
                  <SelectContent alignItemWithTrigger={false}>
                    <SelectItem value="none">None (local only)</SelectItem>
                    <SelectItem value="anthropic">Anthropic</SelectItem>
                    <SelectItem value="gemini">Google Gemini</SelectItem>
                  </SelectContent>
                </Select>
                <p className="text-xs text-muted-foreground">
                  Default is local only. A cloud API key alone does not send
                  data; pick Anthropic or Gemini here to allow fallback when
                  Ollama fails.
                </p>
              </div>
              {cloudProvider === "anthropic" ? (
                <div className="space-y-1">
                  <Label htmlFor="anthropic_key">Anthropic API Key</Label>
                  {initial.api_config.has_anthropic_key ? (
                    <div className="flex items-center gap-2">
                      <p className="text-xs text-muted-foreground">Key saved</p>
                      <Button
                        type="button"
                        variant="ghost"
                        size="sm"
                        className="h-auto px-2 py-0 text-xs"
                        disabled={deleteApiKey.isPending}
                        onClick={() => deleteApiKey.mutate("anthropic")}
                      >
                        Remove saved key
                      </Button>
                    </div>
                  ) : null}
                  <Input
                    id="anthropic_key"
                    type="password"
                    placeholder={
                      initial.api_config.has_anthropic_key
                        ? "Leave blank to keep the saved key"
                        : "sk-ant-…"
                    }
                    autoComplete="off"
                    {...register("api_config.anthropic_api_key")}
                  />
                  <p className="text-xs text-muted-foreground">
                    Optional. Leave blank to keep a saved key. A key set in the
                    environment (
                    <span className="font-mono">ANTHROPIC_API_KEY</span>) still
                    applies after the saved key is removed.
                  </p>
                </div>
              ) : null}
              {cloudProvider === "gemini" ? (
                <div className="space-y-1">
                  <Label htmlFor="gemini_key">Gemini API Key</Label>
                  {initial.api_config.has_gemini_key ? (
                    <div className="flex items-center gap-2">
                      <p className="text-xs text-muted-foreground">Key saved</p>
                      <Button
                        type="button"
                        variant="ghost"
                        size="sm"
                        className="h-auto px-2 py-0 text-xs"
                        disabled={deleteApiKey.isPending}
                        onClick={() => deleteApiKey.mutate("gemini")}
                      >
                        Remove saved key
                      </Button>
                    </div>
                  ) : null}
                  <Input
                    id="gemini_key"
                    type="password"
                    placeholder={
                      initial.api_config.has_gemini_key
                        ? "Leave blank to keep the saved key"
                        : "AIza…"
                    }
                    autoComplete="off"
                    {...register("api_config.gemini_api_key")}
                  />
                  <p className="text-xs text-muted-foreground">
                    Optional. Leave blank to keep a saved key. A key set in the
                    environment (
                    <span className="font-mono">GEMINI_API_KEY</span>) still
                    applies after the saved key is removed.
                  </p>
                </div>
              ) : null}
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="text-base">Ollama Models</CardTitle>
            </CardHeader>
            <CardContent className="space-y-4">
              <p className="text-xs text-muted-foreground">
                Job Raider routes work through two local Ollama tiers: a{" "}
                <span className="font-medium text-foreground">small</span> model
                for frequent, lower-stakes steps, and a{" "}
                <span className="font-medium text-foreground">large</span> model
                for writing and deeper analysis. Prefer a faster/cheaper tag for
                small and a stronger tag for large. Recommended defaults are{" "}
                <span className="font-mono">{recommendedSmall}</span> and{" "}
                <span className="font-mono">{recommendedLarge}</span>. Thinking
                models (for example Gemma 4) can leave letter bodies blank if
                they spend their token budget on internal reasoning;
                cover-letter generation opts out of thinking for that call only.
              </p>
              {installed.length === 0 && (
                <p className="text-xs text-amber-700 dark:text-amber-400">
                  No models detected at the configured Ollama host. Dropdowns
                  may still show your last-saved choices (marked not installed)
                  until the host is reachable. With the API in Docker, set the
                  host to{" "}
                  <span className="font-mono">host.docker.internal:11434</span>{" "}
                  for Ollama on the host machine, pull{" "}
                  <span className="font-mono">qwen2.5:3b</span> /{" "}
                  <span className="font-mono">qwen2.5:7b</span> if needed, save,
                  then refresh.
                </p>
              )}
              {installed.length === 0 && (smallModel || largeModel) && (
                <p className="text-xs text-muted-foreground">
                  Last saved:{" "}
                  <span className="font-mono">{smallModel || "—"}</span> /{" "}
                  <span className="font-mono">{largeModel || "—"}</span>
                </p>
              )}
              <div className="space-y-1">
                <Label htmlFor="ollama_small">
                  Small model (fast / high volume)
                </Label>
                <p className="text-xs text-muted-foreground">
                  Used for job scoring, project and keyword selection, output
                  validation, quick Q&amp;A, trust checks, and cover-letter
                  review. Optimize for speed and cost; quality slips here are
                  easier to recover from than in writing tasks.
                </p>
                <Select
                  value={smallModel}
                  onValueChange={(value) => {
                    if (typeof value === "string" && value) {
                      applyTier(value, largeModel);
                    }
                  }}
                >
                  <SelectTrigger
                    id="ollama_small"
                    className="w-full bg-background dark:bg-input/30"
                  >
                    <SelectValue placeholder="Select a model">
                      {smallModel
                        ? ollamaOptionLabel(
                            smallModel,
                            recommendedSmall,
                            installed,
                          )
                        : null}
                    </SelectValue>
                  </SelectTrigger>
                  <SelectContent alignItemWithTrigger={false}>
                    {smallOptions.length === 0 && smallModel && (
                      <SelectItem value={smallModel}>
                        {ollamaOptionLabel(
                          smallModel,
                          recommendedSmall,
                          installed,
                        )}
                      </SelectItem>
                    )}
                    {smallOptions.map((name) => (
                      <SelectItem key={name} value={name}>
                        {ollamaOptionLabel(name, recommendedSmall, installed)}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>
              <div className="space-y-1">
                <Label htmlFor="ollama_large">
                  Large model (quality / writing)
                </Label>
                <p className="text-xs text-muted-foreground">
                  Used for job-description extraction, resume parsing, writing,
                  and analysis, LinkedIn analysis, classification, cover-letter
                  drafting, and assessment generation or evaluation. Prefer a
                  stronger model here; these outputs are user-facing and harder
                  to fix with a second pass.
                </p>
                <Select
                  value={largeModel}
                  onValueChange={(value) => {
                    if (typeof value === "string" && value) {
                      applyTier(smallModel, value);
                    }
                  }}
                >
                  <SelectTrigger
                    id="ollama_large"
                    className="w-full bg-background dark:bg-input/30"
                  >
                    <SelectValue placeholder="Select a model">
                      {largeModel
                        ? ollamaOptionLabel(
                            largeModel,
                            recommendedLarge,
                            installed,
                          )
                        : null}
                    </SelectValue>
                  </SelectTrigger>
                  <SelectContent alignItemWithTrigger={false}>
                    {largeOptions.length === 0 && largeModel && (
                      <SelectItem value={largeModel}>
                        {ollamaOptionLabel(
                          largeModel,
                          recommendedLarge,
                          installed,
                        )}
                      </SelectItem>
                    )}
                    {largeOptions.map((name) => (
                      <SelectItem key={name} value={name}>
                        {ollamaOptionLabel(name, recommendedLarge, installed)}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>
              <div className="flex flex-wrap gap-2">
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  disabled={!recommendedInstalled}
                  onClick={() => applyTier(recommendedSmall, recommendedLarge)}
                >
                  Use recommended (3b / 7b)
                </Button>
                {installed.length > 0 && (
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    onClick={() => {
                      const first = installed[0];
                      const second = installed[1] ?? installed[0];
                      applyTier(first, second);
                    }}
                  >
                    Use first installed models
                  </Button>
                )}
              </div>
              {!recommendedInstalled && (
                <p className="text-xs text-muted-foreground">
                  Recommended tags{" "}
                  <span className="font-mono">{recommendedSmall}</span> /{" "}
                  <span className="font-mono">{recommendedLarge}</span> are not
                  both installed yet. Pull them with Ollama, or pick from the
                  list above.
                </p>
              )}
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="text-base">Cost Limits</CardTitle>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="space-y-1">
                <Label htmlFor="max_cost">Max API Cost per Run (USD)</Label>
                <Input
                  id="max_cost"
                  type="number"
                  step="0.01"
                  min={0}
                  {...register("cost_limits.max_api_cost_per_run", {
                    valueAsNumber: true,
                  })}
                />
              </div>
              <div className="flex items-center gap-3">
                <Switch
                  id="enable_cache"
                  checked={cacheEnabled}
                  onCheckedChange={(v) =>
                    setValue("cost_limits.enable_cache", v, {
                      shouldDirty: true,
                    })
                  }
                />
                <Label htmlFor="enable_cache">Enable Response Cache</Label>
              </div>
              {cacheEnabled && (
                <div className="space-y-1">
                  <Label htmlFor="cache_ttl">
                    Response Cache TTL (seconds)
                  </Label>
                  <Input
                    id="cache_ttl"
                    type="number"
                    min={0}
                    {...register("cost_limits.cache_ttl", {
                      valueAsNumber: true,
                    })}
                  />
                </div>
              )}
              <div className="flex items-center gap-3">
                <Switch
                  id="enable_prompt_cache"
                  checked={promptCacheEnabled}
                  onCheckedChange={(v) =>
                    setValue("cost_limits.enable_prompt_cache", v, {
                      shouldDirty: true,
                    })
                  }
                />
                <Label htmlFor="enable_prompt_cache">
                  Enable Anthropic Prompt Cache
                </Label>
              </div>
              <p className="text-xs text-muted-foreground">
                Response cache (above) reuses full LLM outputs for allowlisted
                tasks. Prompt cache sends Anthropic system prompts with
                ephemeral prefix caching (kind B). Ollama keep-alive (below)
                keeps local models loaded between requests (kind C).
              </p>
              <div className="flex items-center gap-3">
                <Switch
                  id="enable_jd_llm_extract"
                  checked={useWatch({
                    control,
                    name: "cost_limits.enable_jd_llm_extract",
                  })}
                  onCheckedChange={(v) =>
                    setValue("cost_limits.enable_jd_llm_extract", v, {
                      shouldDirty: true,
                    })
                  }
                />
                <Label htmlFor="enable_jd_llm_extract">
                  LLM JD extract on paste (when rules find no skills)
                </Label>
              </div>
              <div className="flex items-center gap-3">
                <Switch
                  id="enable_company_mission"
                  checked={useWatch({
                    control,
                    name: "cost_limits.enable_company_mission",
                  })}
                  onCheckedChange={(v) =>
                    setValue("cost_limits.enable_company_mission", v, {
                      shouldDirty: true,
                    })
                  }
                />
                <Label htmlFor="enable_company_mission">
                  Company mission grounding (cover letter; verify-or-skip)
                </Label>
              </div>
              <p className="text-xs text-muted-foreground">
                When on, Generate may search the public web for a short verified
                company-mission brief. Ambiguous matches skip silently into the
                letter (no invented mission). Default off.
              </p>
              <div className="flex items-center gap-3">
                <Switch
                  id="enable_company_site_search"
                  checked={useWatch({
                    control,
                    name: "cost_limits.enable_company_site_search",
                  })}
                  onCheckedChange={(v) =>
                    setValue("cost_limits.enable_company_site_search", v, {
                      shouldDirty: true,
                    })
                  }
                />
                <Label htmlFor="enable_company_site_search">
                  Company site search
                </Label>
              </div>
              <p className="text-xs text-muted-foreground">
                When on, the Find company site button in job details searches
                the company&apos;s own site or applicant tracking system for the
                job. Only a verified page is shown. Default on. This switch is
                for the Find company site button only, and it does not add jobs.
                The job source is the Company career sites card.
              </p>
              <div className="space-y-1">
                <Label htmlFor="ollama_keep_alive">Ollama keep_alive</Label>
                <Input
                  id="ollama_keep_alive"
                  placeholder="e.g. 5m, 30m, -1 (blank = Ollama default)"
                  {...register("cost_limits.ollama_keep_alive")}
                />
                <p className="text-xs text-muted-foreground">
                  Optional duration to keep Ollama models loaded after each chat
                  request. Leave blank to use Ollama defaults.
                </p>
              </div>
              <div className="flex items-center gap-3">
                <Switch
                  id="ollama_one_model_at_a_time"
                  checked={useWatch({
                    control,
                    name: "cost_limits.ollama_one_model_at_a_time",
                  })}
                  onCheckedChange={(v) =>
                    setValue("cost_limits.ollama_one_model_at_a_time", v, {
                      shouldDirty: true,
                    })
                  }
                />
                <Label htmlFor="ollama_one_model_at_a_time">
                  One local model at a time
                </Label>
              </div>
              <p className="text-xs text-muted-foreground">
                Unloads other Ollama models before each call, so only one is in
                GPU memory. Keep on for GPUs of 8 GB or less; turn off if your
                GPU has room for several models. Default on.
              </p>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="text-base">Company career sites</CardTitle>
            </CardHeader>
            <CardContent className="space-y-3">
              <div className="flex items-center gap-3">
                <Switch
                  id="company_sites_enabled"
                  checked={companySitesEnabled}
                  onCheckedChange={(value) =>
                    setValue("sources.company_sites_enabled", value, {
                      shouldDirty: true,
                    })
                  }
                />
                <Label htmlFor="company_sites_enabled">
                  Company career sites
                </Label>
              </div>
              <p className="text-xs text-muted-foreground">
                When on, Pipeline and Jobs can include jobs from company job
                boards. Default off.
              </p>
            </CardContent>
          </Card>

          <Card
            className={
              companySitesEnabled ? undefined : "opacity-60 saturate-50"
            }
          >
            <CardHeader>
              <CardTitle className="text-base">Target companies</CardTitle>
            </CardHeader>
            <CardContent className="space-y-3">
              {!companySitesEnabled && (
                <p className="text-xs text-muted-foreground">
                  Turn on Company career sites to use target companies.
                </p>
              )}
              <p className="text-xs text-muted-foreground">
                One company name or board link per line. A name is searched at
                the next run. A supported board link is saved with no network
                call. Removing a line keeps the board that was already stored.
              </p>
              <div className="space-y-2">
                <Label htmlFor="company_site_targets">Target companies</Label>
                <textarea
                  id="company_site_targets"
                  rows={4}
                  placeholder="One company name or board link per line"
                  readOnly={!companySitesEnabled}
                  aria-disabled={!companySitesEnabled}
                  className={
                    companySitesEnabled
                      ? "w-full rounded-lg border border-input bg-transparent px-2.5 py-1 text-sm outline-none focus-visible:border-ring focus-visible:ring-3 focus-visible:ring-ring/50"
                      : "w-full cursor-not-allowed rounded-lg border border-input bg-muted/40 px-2.5 py-1 text-sm text-muted-foreground outline-none"
                  }
                  {...register("sources.target_text")}
                />
              </div>
              {savedTargets.length > 0 && (
                <ul className="space-y-2 text-xs text-muted-foreground">
                  {savedTargets.map((row) => {
                    const pendingAgain = searchAgainNames.has(row.text);
                    const stateLabel = pendingAgain
                      ? "will search again after you save"
                      : companySiteTargetState(row);
                    return (
                      <li
                        key={row.text}
                        className="flex flex-wrap items-center gap-x-1 gap-y-1"
                      >
                        <span>
                          {row.text}: {stateLabel}
                        </span>
                        {companySitesEnabled &&
                          row.status === "not_found" &&
                          !pendingAgain && (
                            <Button
                              type="button"
                              variant="outline"
                              size="sm"
                              className="h-6 px-2 text-xs"
                              onClick={() => {
                                setSearchAgainNames((prev) => {
                                  const next = new Set(prev);
                                  next.add(row.text);
                                  return next;
                                });
                                setSearchAgainDirty(true);
                              }}
                            >
                              Search again
                            </Button>
                          )}
                      </li>
                    );
                  })}
                </ul>
              )}
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="text-base">Hardware Fit</CardTitle>
            </CardHeader>
            <CardContent className="space-y-1">
              <Label htmlFor="vram_headroom_percent">
                GPU memory budget (%)
              </Label>
              <Input
                id="vram_headroom_percent"
                type="number"
                min={30}
                max={100}
                step={1}
                {...register("hardware.vram_headroom_percent", {
                  valueAsNumber: true,
                })}
              />
              <p className="text-xs text-muted-foreground">
                Share of the total GPU memory that a local model may use. Models
                above it are labelled over budget, and a pull asks you to
                confirm. Default 75. Needs llmfit (optional and recommended).
              </p>
            </CardContent>
          </Card>
        </div>

        {/* Right col — Model Parameters */}
        <Card className="h-fit">
          <CardHeader>
            <CardTitle className="text-base">Model Parameters</CardTitle>
          </CardHeader>
          <CardContent className="space-y-6">
            <div className="space-y-2">
              <div className="flex items-center justify-between">
                <Label>Temperature</Label>
                <span className="text-sm font-mono text-foreground">
                  {temperature.toFixed(2)}
                </span>
              </div>
              <Slider
                min={0}
                max={2}
                step={0.01}
                value={[temperature]}
                onValueChange={(v) => {
                  const val = Array.isArray(v) ? v[0] : (v as number);
                  setValue("model_params.temperature", val, {
                    shouldDirty: true,
                  });
                }}
              />
              <p className="text-xs text-muted-foreground">
                Lower = more focused. Higher = more creative.
              </p>
            </div>

            <div className="space-y-2">
              <div className="flex items-center justify-between">
                <Label>Top P</Label>
                <span className="text-sm font-mono text-foreground">
                  {topP.toFixed(2)}
                </span>
              </div>
              <Slider
                min={0}
                max={1}
                step={0.01}
                value={[topP]}
                onValueChange={(v) => {
                  const val = Array.isArray(v) ? v[0] : (v as number);
                  setValue("model_params.top_p", val, { shouldDirty: true });
                }}
              />
              <p className="text-xs text-muted-foreground">
                Nucleus sampling cutoff. 0.9 is a good default.
              </p>
            </div>

            <div className="space-y-1">
              <Label htmlFor="max_tokens">Max Tokens</Label>
              <Input
                id="max_tokens"
                type="number"
                min={1}
                max={32000}
                {...register("model_params.max_tokens", {
                  valueAsNumber: true,
                })}
              />
              <p className="text-xs text-muted-foreground">
                Maximum response length. 4096 covers most tasks.
              </p>
            </div>
          </CardContent>
        </Card>
      </div>

      {/* Actions */}
      <div className="flex gap-3 border-t pt-4">
        <Button
          type="submit"
          disabled={
            save.isPending || (!isDirty && !modelsDirty && !searchAgainDirty)
          }
        >
          {save.isPending ? "Saving…" : "Save Settings"}
        </Button>
        <Button
          type="button"
          variant="outline"
          onClick={() => handleSubmit((v) => validate.mutate(v))()}
          disabled={validate.isPending}
        >
          Validate
        </Button>
        <Button
          type="button"
          variant="ghost"
          onClick={() => reset.mutate()}
          disabled={reset.isPending}
          className="ml-auto text-red-600 hover:text-red-700"
        >
          Reset to Defaults
        </Button>
      </div>
    </form>
  );
}

// ── Page ──────────────────────────────────────────────────────────────────────

/**
 * Settings page: always renders chrome, with loading/error inside the container.
 *
 * @returns Settings page with API, model, and cost configuration.
 */
export default function SettingsPage() {
  const qc = useQueryClient();
  const [formVersion, setFormVersion] = useState(0);
  const { data, isLoading, isError } = useQuery({
    queryKey: ["settings"],
    queryFn: settingsApi.get,
    staleTime: 60_000,
  });
  const replaceFormValues = (settings: AppSettings) => {
    qc.setQueryData(["settings"], settings);
    setFormVersion((version) => version + 1);
  };

  return (
    <PageContainer variant="wide">
      <PageHeader
        title="Settings"
        subtitle="Configure model routing, API keys, and cost limits."
      />
      <CinematicAtmosphereToggle />
      <OllamaModelsCard />
      {isLoading && (
        <p className="text-sm text-muted-foreground">Loading settings…</p>
      )}
      {isError && <QueryErrorBanner message="Failed to load settings." />}
      {data && (
        <SettingsForm
          key={formVersion}
          initial={data}
          replaceFormValues={replaceFormValues}
        />
      )}
    </PageContainer>
  );
}
