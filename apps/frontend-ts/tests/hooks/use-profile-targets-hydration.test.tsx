/**
 * Hydration test for `useProfileTargets`.
 *
 * The server renders with an empty query cache. In the browser, another
 * component can load the profile before the page hydrates, so the first
 * client render can already have the profile. The hook must give the same
 * values as the server on that first render, else React reports a hydration
 * mismatch (seen on the Jobs page "Use profile targets" switch).
 */

import { act } from "react";
import { hydrateRoot } from "react-dom/client";
import { renderToString } from "react-dom/server";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, describe, expect, it, vi } from "vitest";

import { useProfileTargets } from "@/lib/hooks/use-profile-targets";

vi.mock("@/lib/api/profile", () => ({
  profileApi: { get: vi.fn(() => new Promise(() => {})) },
}));

/**
 * Show the hook values as attributes.
 *
 * @returns A span with the hook values.
 */
function Probe() {
  const { hasKeywords, targets } = useProfileTargets();
  return (
    <span
      data-testid="probe"
      data-has={String(hasKeywords)}
      data-targets={String(targets !== null)}
    />
  );
}

/**
 * Wrap the probe in a query provider.
 *
 * @param client - The query client to use.
 * @returns The wrapped probe.
 */
function App({ client }: { client: QueryClient }) {
  return (
    <QueryClientProvider client={client}>
      <Probe />
    </QueryClientProvider>
  );
}

afterEach(() => {
  document.body.innerHTML = "";
});

describe("useProfileTargets hydration", () => {
  it("matches the server render when the profile is already cached", async () => {
    const serverHtml = renderToString(<App client={new QueryClient()} />);
    const container = document.createElement("div");
    container.innerHTML = serverHtml;
    document.body.appendChild(container);
    const client = new QueryClient();
    client.setQueryData(["profile"], {
      target_job: { keywords: ["AI Engineer"], locations: ["Singapore"] },
    });
    const onRecoverableError = vi.fn();

    await act(async () => {
      hydrateRoot(container, <App client={client} />, { onRecoverableError });
    });

    expect(onRecoverableError).not.toHaveBeenCalled();
    const probe = container.querySelector("[data-testid=probe]");
    expect(probe).toHaveAttribute("data-has", "true");
    expect(probe).toHaveAttribute("data-targets", "true");
  });
});
