"use client";

import { useQuery } from "@tanstack/react-query";
import { jobsApi } from "@/lib/api/jobs";
import type { JobSourceOption } from "@/lib/types/api";

/** Values returned by `useJobSources`. */
export interface JobSourcesState {
  /** Sources that the backend has registered, or null until they are known. */
  sources: string[] | null;
  /** Sources selected by default for a new run, or null until they are known. */
  defaultSources: string[] | null;
  /** Raw source rows from the API, or null until loaded. */
  sourceOptions: JobSourceOption[] | null;
  /** True while the list loads. */
  isLoading: boolean;
  /** True when the list could not be loaded. */
  isError: boolean;
  /** Load the list again (after an error). */
  retry: () => void;
}

/**
 * Normalize the jobs/sources API payload.
 *
 * @param list - The `sources` field from the API.
 * @returns Parsed options, or null when the shape is invalid.
 */
function parseSourceOptions(
  list: unknown,
): { options: JobSourceOption[]; ids: string[]; defaults: string[] } | null {
  if (!Array.isArray(list)) {
    return null;
  }
  if (list.length === 0) {
    return { options: [], ids: [], defaults: [] };
  }
  const first = list[0];
  if (typeof first === "string") {
    const ids = list as string[];
    return {
      options: ids.map((id) => ({ id, default: true })),
      ids,
      defaults: ids,
    };
  }
  const options = list as JobSourceOption[];
  const ids = options.map((row) => row.id);
  const defaults = options.filter((row) => row.default).map((row) => row.id);
  return { options, ids, defaults };
}

/**
 * Load the job sources that the backend has registered.
 *
 * There is no built-in fallback list: while the list loads or after it fails,
 * `sources` is null, so a page never shows a guessed list as if it were real.
 *
 * @returns The source list state and a retry function.
 */
export function useJobSources(): JobSourcesState {
  const query = useQuery({
    queryKey: ["job-sources"],
    queryFn: jobsApi.getSources,
    staleTime: Infinity,
  });

  const parsed = parseSourceOptions(query.data?.sources);
  const isValid = parsed !== null;

  return {
    sources: isValid ? parsed.ids : null,
    defaultSources: isValid ? parsed.defaults : null,
    sourceOptions: isValid ? parsed.options : null,
    isLoading: query.isPending && !query.isError,
    isError: query.isError || (query.isSuccess && !isValid),
    retry: () => {
      void query.refetch();
    },
  };
}
