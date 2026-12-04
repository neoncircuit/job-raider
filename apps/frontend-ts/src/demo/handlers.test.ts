import { afterEach, describe, expect, it, vi } from "vitest";

import { demoShortlistForVisitor, isDemoScrapedToday } from "./handlers";

afterEach(() => {
  vi.useRealTimers();
});

describe("demo scraped-today dates", () => {
  it("marks seed jobs true on the same local calendar date", () => {
    vi.useFakeTimers();
    vi.setSystemTime(new Date("2026-12-03T12:00:00"));

    expect(isDemoScrapedToday("2026-12-03T12:00:00")).toBe(true);
  });

  it("marks seed jobs false on a later local calendar date", () => {
    vi.useFakeTimers();
    vi.setSystemTime(new Date("2026-12-04T12:00:00"));

    expect(isDemoScrapedToday("2026-12-03T12:00:00")).toBe(false);
    const shortlist = demoShortlistForVisitor();
    expect(shortlist.jobs.every((job) => job.scraped_today === false)).toBe(
      true,
    );
  });
});
