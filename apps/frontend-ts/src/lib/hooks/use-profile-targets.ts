"use client";

import { useQuery } from "@tanstack/react-query";
import { profileApi } from "@/lib/api/profile";
import { useIsClient } from "@/lib/hooks/use-is-client";
import type { TargetJob } from "@/lib/types/api";

/** Values returned by `useProfileTargets`. */
export interface ProfileTargetsState {
  /** The active profile's job targets, or null before they are known. */
  targets: TargetJob | null;
  /** True when the targets have keywords to apply. */
  hasKeywords: boolean;
  /** True while the profile query loads. */
  isLoading: boolean;
  /** True when the profile query failed. */
  isError: boolean;
}

/**
 * Load the active profile's job targets for optional Pipeline/Jobs prefill.
 *
 * The server renders with an empty query cache, but in the browser another
 * component can load the profile before the page hydrates. So the targets are
 * held back until the component has mounted: the first client render then
 * matches the server render, and React reports no hydration mismatch.
 *
 * @returns Targets, loading flag, and whether keywords are available to apply.
 */
export function useProfileTargets(): ProfileTargetsState {
  const isClient = useIsClient();
  const query = useQuery({
    queryKey: ["profile"],
    queryFn: profileApi.get,
    staleTime: 60_000,
    retry: false,
  });

  const targets: TargetJob | null = isClient
    ? (query.data?.target_job ?? null)
    : null;
  const hasKeywords = (targets?.keywords?.length ?? 0) > 0;

  return {
    targets,
    hasKeywords,
    isLoading: !isClient || query.isLoading || query.isPending,
    isError: query.isError,
  };
}
