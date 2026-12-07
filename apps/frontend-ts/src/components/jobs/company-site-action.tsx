"use client";

import { useEffect, useRef, useState } from "react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { jobsApi } from "@/lib/api/jobs";
import { useTrackCompanySiteApplication } from "@/lib/hooks/use-jobs";
import type { CompanySiteResult, JobListing } from "@/lib/types/api";

interface CompanySiteActionProps {
  /** Job whose company site is searched. */
  job: JobListing;
}

/**
 * Job detail action: find the job on the company's own site or ATS.
 *
 * Shows a working state while the search runs, then a labelled link for a
 * verified posting or careers page, or a short message when none was found.
 * The result belongs to one job. A change of job clears it, and a slow reply
 * for the previous job is ignored.
 *
 * @param props - The job to search for.
 * @returns The search button, the company site link, or a status message.
 */
export function CompanySiteAction({ job }: CompanySiteActionProps) {
  const [searching, setSearching] = useState(false);
  const [result, setResult] = useState<CompanySiteResult | null>(null);
  const [trackedJobId, setTrackedJobId] = useState(job.job_id);
  const track = useTrackCompanySiteApplication();
  const jobIdRef = useRef(job.job_id);
  if (job.job_id !== trackedJobId) {
    setTrackedJobId(job.job_id);
    setSearching(false);
    setResult(null);
  }

  useEffect(() => {
    jobIdRef.current = job.job_id;
    return () => {
      jobIdRef.current = "";
    };
  }, [job.job_id]);

  const search = async (refresh: boolean) => {
    const requestedId = job.job_id;
    setSearching(true);
    try {
      const found = await jobsApi.getCompanySite(requestedId, refresh);
      if (jobIdRef.current !== requestedId) return;
      setResult(found);
    } catch {
      if (jobIdRef.current !== requestedId) return;
      toast.error("Company site search failed. Try again.");
    } finally {
      if (jobIdRef.current === requestedId) setSearching(false);
    }
  };

  if (searching) {
    return (
      <Button size="sm" variant="outline" disabled>
        Searching company site...
      </Button>
    );
  }

  if (!result) {
    return (
      <Button size="sm" variant="outline" onClick={() => search(false)}>
        Find company site
      </Button>
    );
  }

  if (result.level === "disabled") {
    return (
      <p className="flex-1 text-xs text-muted-foreground self-center">
        Company site search is off. Turn it on in Settings.
      </p>
    );
  }

  const searchAgain = (
    <Button size="sm" variant="ghost" onClick={() => search(true)}>
      Search again
    </Button>
  );

  if (result.url && (result.level === "exact" || result.level === "careers")) {
    const label =
      result.level === "exact"
        ? "Apply on company site"
        : "Company careers page";
    const verifiedUrl = result.url;
    const level = result.level;
    return (
      <div className="flex flex-1 flex-wrap gap-2">
        <a
          href={verifiedUrl}
          target="_blank"
          rel="noreferrer"
          className="flex-1"
        >
          <Button size="sm" variant="outline" className="w-full">
            {label}
          </Button>
        </a>
        <Button
          size="sm"
          variant="secondary"
          disabled={track.isPending}
          onClick={() => track.mutate({ job, companyUrl: verifiedUrl, level })}
        >
          Applied on company site
        </Button>
        {searchAgain}
      </div>
    );
  }

  return (
    <div className="flex flex-1 flex-wrap items-center gap-2">
      <div className="min-w-0 flex-1">
        <p className="text-xs text-muted-foreground">
          No company page was verified. Use the portal link.
        </p>
        {result.evidence.length > 0 && (
          <ul className="mt-1 list-disc pl-4 text-xs text-muted-foreground">
            {result.evidence.map((line, index) => (
              <li key={`${line}-${index}`}>{line}</li>
            ))}
          </ul>
        )}
      </div>
      {searchAgain}
    </div>
  );
}
