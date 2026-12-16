"use client";

import { useState } from "react";
import { useForm, useWatch } from "react-hook-form";
import { toast } from "sonner";
import Link from "next/link";
import { Search } from "lucide-react";
import { splitList } from "@/lib/utils/split-list";
import type { JobSearchRequest } from "@/lib/api/jobs";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Switch } from "@/components/ui/switch";
import { SourceSelector } from "./source-selector";
import { createLogger } from "@/lib/logger";
import { useJobSources } from "@/lib/hooks/use-job-sources";
import { useProfileTargets } from "@/lib/hooks/use-profile-targets";

const logger = createLogger("SearchBar");

export interface SearchValues {
  keywords: string;
  location: string;
  remoteOnly: boolean;
  freshGrad: boolean;
  limit: number;
}

interface SearchBarProps {
  /** Called with a backend search request when sources are selected. */
  onSearch: (request: JobSearchRequest) => void;
  /** Called with a Google query string when no sources are selected. */
  onGoogleSearch: (query: string) => void;
  /** Restored Jobs search so the form matches the last committed query. */
  initialRequest?: JobSearchRequest | null;
  /** Restored Google fallback query when no structured search is active. */
  initialGoogleQuery?: string | null;
}

/**
 * Job search form with source selection and remote-only toggle.
 *
 * Optionally prefills from profile targets when the user opts in.
 * The form only collects inputs and delegates execution to the parent page,
 * which owns the TanStack Query search state.
 */
export function SearchBar({
  onSearch,
  onGoogleSearch,
  initialRequest = null,
  initialGoogleQuery = null,
}: SearchBarProps) {
  const restoredKeywords =
    initialRequest?.keywords.join(", ") ??
    (initialGoogleQuery ? initialGoogleQuery.replace(/\s+jobs$/i, "") : "");
  const { register, handleSubmit, control, setValue } = useForm<SearchValues>({
    defaultValues: {
      keywords: restoredKeywords,
      location: initialRequest?.locations?.[0] ?? "Singapore",
      remoteOnly: initialRequest?.remote_only ?? false,
      freshGrad: initialRequest?.fresh_grad_mode ?? false,
      limit: initialRequest?.limit ?? 50,
    },
  });

  const { targets, hasKeywords } = useProfileTargets();
  const [applyTargetsEnabled, setApplyTargetsEnabled] = useState(false);

  const sourceList = useJobSources();
  const available = sourceList.sources ?? [];
  /** Null means "follow the backend list"; set once the user edits. */
  const [manualSources, setManualSources] = useState<string[] | null>(
    initialRequest?.sources ?? null,
  );

  /** Undefined until the list is known: the backend then uses its default. */
  const requestSources =
    manualSources ??
    sourceList.defaultSources ??
    sourceList.sources ??
    undefined;
  const selectedSources = requestSources ?? [];
  const noSources = requestSources !== undefined && requestSources.length === 0;

  const remoteOnly = useWatch({ control, name: "remoteOnly" });
  const freshGrad = useWatch({ control, name: "freshGrad" });

  /**
   * Toggle profile-target prefill for this search form.
   *
   * @param enabled - Whether to apply profile keywords/locations.
   */
  const applyProfileTargets = (enabled: boolean) => {
    setApplyTargetsEnabled(enabled);
    if (!enabled || !targets) return;
    setValue("keywords", (targets.keywords ?? []).join(", "));
    setValue("location", (targets.locations ?? []).join(", "));
    if (targets.remote_preference) {
      setValue("remoteOnly", true);
    }
  };

  const handleFormSubmit = handleSubmit((values) => {
    const keywordsArray = splitList(values.keywords);
    if (keywordsArray.length === 0) {
      toast.error("Please enter at least one keyword");
      return;
    }

    if (noSources) {
      const q = [values.keywords, values.location, "jobs"]
        .filter(Boolean)
        .join(" ");
      logger.info(`No sources selected, falling back to Google search: ${q}`);
      onGoogleSearch(q);
      return;
    }

    const request: JobSearchRequest = {
      keywords: keywordsArray,
      locations: values.location ? [values.location] : [],
      sources: requestSources,
      limit: values.limit,
      remote_only: values.remoteOnly,
      fresh_grad_mode: values.freshGrad,
    };

    logger.info(`Submitting search request: ${JSON.stringify(request)}`);
    onSearch(request);
  });

  return (
    <form onSubmit={handleFormSubmit} className="space-y-3">
      <div className="flex flex-wrap items-center gap-3">
        <div className="flex items-center gap-2">
          <Switch
            id="use-profile-targets-jobs"
            checked={applyTargetsEnabled}
            disabled={!hasKeywords}
            onCheckedChange={applyProfileTargets}
          />
          <Label
            htmlFor="use-profile-targets-jobs"
            className="cursor-pointer text-sm"
          >
            Use profile targets
          </Label>
        </div>
        {hasKeywords ? (
          <p className="text-xs text-muted-foreground">
            Copies your saved Job Targets from the{" "}
            <Link href="/profile" className="underline hover:text-foreground">
              Profile page
            </Link>
            .
          </p>
        ) : (
          <p className="text-xs text-muted-foreground">
            Set keywords on{" "}
            <Link href="/profile" className="underline hover:text-foreground">
              Profile
            </Link>{" "}
            to enable.
          </p>
        )}
      </div>

      <div className="flex flex-wrap gap-3 items-end">
        <div className="flex-1 min-w-[280px] space-y-1">
          <Label htmlFor="keywords">Keywords</Label>
          <Input
            id="keywords"
            placeholder="Python, FastAPI, remote…"
            {...register("keywords")}
          />
        </div>
        <div className="w-56 space-y-1">
          <Label htmlFor="location">Location</Label>
          <Input
            id="location"
            placeholder="Singapore"
            {...register("location")}
          />
        </div>
        <div className="space-y-1">
          <Label>Sources</Label>
          <SourceSelector
            available={available}
            selected={selectedSources}
            onChange={setManualSources}
            isLoading={sourceList.isLoading}
            loadError={sourceList.isError}
            onRetry={sourceList.retry}
          />
        </div>
        <div className="flex items-center gap-2 pb-0.5">
          <Switch
            id="remote"
            checked={remoteOnly}
            onCheckedChange={(v) => setValue("remoteOnly", v)}
          />
          <Label htmlFor="remote" className="cursor-pointer">
            Remote only
          </Label>
        </div>
        <div className="flex items-center gap-2 pb-0.5">
          <Switch
            id="fresh-grad"
            checked={freshGrad}
            onCheckedChange={(v) => setValue("freshGrad", v)}
          />
          <Label
            htmlFor="fresh-grad"
            className="cursor-pointer"
            title="Boost junior and graduate roles when scoring"
          >
            Fresh graduate
          </Label>
        </div>
        <Button type="submit" variant={noSources ? "outline" : "default"}>
          <Search className="mr-1.5 h-4 w-4" />
          {noSources ? "Search Google" : "Search"}
        </Button>
      </div>
    </form>
  );
}
