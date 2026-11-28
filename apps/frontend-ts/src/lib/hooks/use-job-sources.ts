"use client";

import { useQuery } from "@tanstack/react-query";
import { jobsApi } from "@/lib/api/jobs";

/** Values returned by `useJobSources`. */
export interface JobSourcesState {
  /** Sources that the backend has registered, or null until they are known. */
  sources: string[] | null;
  /** True while the list loads. */
  isLoading: boolean;
  /** True when the list could not be loaded. */
  isError: boolean;
  /** Load the list again (after an error). */
  retry: () => void;
}

/**
 * Load the job sources that the backend has registered.
 *
 * There is no built-in fallback list: while the list loads or after it fails,
 * `sources` is null, so a page never shows a guessed list as if it were real.
 * A request may then leave its sources out, and the backend uses its own
 * default.
 *
 * @returns The source list state and a retry function.
 */
export function useJobSources(): JobSourcesState {
  const query = useQuery({
    queryKey: ["job-sources"],
    queryFn: jobsApi.getSources,
    staleTime: Infinity,
  });

  const list = query.data?.sources;
  const isValid = Array.isArray(list);

  return {
    sources: isValid ? list : null,
    isLoading: query.isPending && !query.isError,
    // A reply without a source list counts as a failed load.
    isError: query.isError || (query.isSuccess && !isValid),
    retry: () => {
      void query.refetch();
    },
  };
}
