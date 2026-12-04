/**
 * MSW handlers of the demo (Step 4).
 *
 * Reads return the demo data. Any other request gets a 501 with a readable
 * message: the API client does not retry a 501, so no page waits. Nothing
 * changes state, because a demo must not pretend that an action took effect.
 */

import { http, HttpResponse } from "msw";

import {
  demoApplications,
  demoHardwareFit,
  demoHealth,
  demoHistory,
  demoLetter,
  demoMetrics,
  demoModels,
  demoOllamaModels,
  demoProfile,
  demoResources,
  demoSettings,
  demoShortlist,
} from "./data";

export const NOT_IN_DEMO =
  "This needs the local backend, so it is not in the demo.";
export const ONE_SAMPLE_LETTER =
  "The demo has one sample letter. Open the first job on the Jobs page.";

/**
 * Match a path of the API proxy, on any host and base path.
 *
 * @param path - The backend path.
 * @returns The MSW path pattern.
 */
function api(path: string): string {
  return `*/api/proxy${path}`;
}

/**
 * Return whether a demo job was scraped on the visitor's local calendar date.
 *
 * @param scrapedAt - ISO timestamp from the demo seed.
 * @param visitorNow - Visitor-local date used for comparison.
 * @returns True when both calendar dates are the same.
 */
export function isDemoScrapedToday(
  scrapedAt: string | null | undefined,
  visitorNow: Date = new Date(),
): boolean {
  if (!scrapedAt) return false;
  const scraped = new Date(scrapedAt);
  if (Number.isNaN(scraped.getTime())) return false;
  return (
    scraped.getFullYear() === visitorNow.getFullYear() &&
    scraped.getMonth() === visitorNow.getMonth() &&
    scraped.getDate() === visitorNow.getDate()
  );
}

/**
 * Return demo jobs with scraped_today resolved for the visitor's local date.
 *
 * @param visitorNow - Visitor-local date used for comparison.
 * @returns A shortlist payload copy with resolved flags.
 */
export function demoShortlistForVisitor(visitorNow: Date = new Date()) {
  return {
    ...demoShortlist,
    jobs: demoShortlist.jobs.map((job) => ({
      ...job,
      scraped_today: isDemoScrapedToday(job.scraped_at, visitorNow),
    })),
  };
}

/**
 * Answer a request that the demo cannot serve.
 *
 * @param detail - The message for the user.
 * @returns The response.
 */
function notInDemo(detail: string = NOT_IN_DEMO): HttpResponse<{
  detail: string;
}> {
  return HttpResponse.json({ detail }, { status: 501 });
}

export const handlers = [
  http.get(api("/health"), () => HttpResponse.json(demoHealth)),
  http.get(api("/health/resources"), () => HttpResponse.json(demoResources)),
  http.get(api("/metrics/summary"), () => HttpResponse.json(demoMetrics)),
  http.get(api("/pipeline/history"), () => HttpResponse.json(demoHistory)),
  http.get(api("/pipeline/shortlist/latest"), () =>
    HttpResponse.json(demoShortlistForVisitor()),
  ),
  http.get(api("/profile"), () => HttpResponse.json(demoProfile)),
  http.get(api("/settings/"), () => HttpResponse.json(demoSettings)),
  http.get(api("/settings/models"), () => HttpResponse.json(demoModels)),
  http.get(api("/settings/ollama/models"), () =>
    HttpResponse.json(demoOllamaModels),
  ),
  http.get(api("/settings/ollama/pull/status"), () =>
    HttpResponse.json({ status: "idle" }),
  ),
  http.get(api("/hardware/fit"), () => HttpResponse.json(demoHardwareFit)),
  http.get(api("/applications/dashboard"), () =>
    HttpResponse.json(demoApplications),
  ),
  http.get(api("/applications/:applicationId"), ({ params }) => {
    const row = demoApplications.applications.find(
      (item) => item.application_id === params.applicationId,
    );
    if (!row) {
      return notInDemo();
    }
    return HttpResponse.json({
      ...row,
      interviews: [],
      timeline_notes: [],
      metadata: {},
    });
  }),
  http.get(api("/jobs/sources"), () =>
    HttpResponse.json({
      sources: ["mycareersfuture", "jobstreet", "company_site"],
    }),
  ),
  http.post(api("/profile/suggest-targets"), () =>
    HttpResponse.json({
      suggestions: [
        "Machine Learning Engineer",
        "AI Engineer",
        "Data Scientist",
        "Software Engineer",
        "Data Engineer",
      ],
      source: "llm",
    }),
  ),
  http.get(api("/jobs/:jobId"), ({ params }) => {
    const shortlist = demoShortlistForVisitor();
    const job = shortlist.jobs.find((item) => item.job_id === params.jobId);
    return job ? HttpResponse.json(job) : notInDemo();
  }),
  http.post(api("/jobs/search"), () => {
    const shortlist = demoShortlistForVisitor();
    return HttpResponse.json({
      total: shortlist.jobs.length,
      jobs: shortlist.jobs,
    });
  }),
  http.post(api("/jobs/:jobId/cover-letter"), ({ params }) =>
    params.jobId === demoLetter.job_id
      ? HttpResponse.json(demoLetter)
      : notInDemo(ONE_SAMPLE_LETTER),
  ),
  http.post(api("/cover-letter/manual"), () => notInDemo(ONE_SAMPLE_LETTER)),
  http.all(api("/*"), () => notInDemo()),
];
