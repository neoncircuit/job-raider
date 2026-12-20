"use client";

import { useEffect, useState } from "react";
import type { ReactNode } from "react";

import { Button } from "@/components/ui/button";

/**
 * How long the gate waits for the demo's service worker. A worker that never
 * takes control of the page (after a hard reload, or an old worker that waits)
 * would otherwise hold "Starting the demo..." on screen for ever.
 */
const DEMO_START_TIMEOUT_MS = 15_000;

type GateState = "starting" | "ready" | "failed" | "timeout";

interface DemoGateProps {
  /** The app. */
  children: ReactNode;
  /** Milliseconds to wait for the worker before the gate stops waiting. */
  startTimeoutMs?: number;
}

/**
 * Hold the app until the demo's service worker answers requests.
 *
 * In the server build this renders its children and nothing else. The checks
 * of `NEXT_PUBLIC_DEMO_MODE` are written out in full, so that build drops the
 * import of the demo code.
 *
 * @param props - The app and the optional wait limit.
 * @returns The app, or a message while the demo starts or when it cannot.
 */
export function DemoGate({
  children,
  startTimeoutMs = DEMO_START_TIMEOUT_MS,
}: DemoGateProps) {
  const [state, setState] = useState<GateState>(
    process.env.NEXT_PUBLIC_DEMO_MODE === "1" ? "starting" : "ready",
  );

  useEffect(() => {
    if (process.env.NEXT_PUBLIC_DEMO_MODE !== "1") {
      return;
    }
    // Only the first result counts: a worker that answers after the limit
    // does not replace the message.
    let settled = false;
    const settle = (next: GateState) => {
      if (!settled) {
        settled = true;
        setState(next);
      }
    };
    const timer = setTimeout(() => settle("timeout"), startTimeoutMs);
    import("@/demo/start")
      .then(({ startDemo }) => startDemo())
      .then(
        () => settle("ready"),
        () => settle("failed"),
      );
    return () => {
      settled = true;
      clearTimeout(timer);
    };
  }, [startTimeoutMs]);

  if (state === "ready") {
    return children;
  }
  if (state === "timeout") {
    return (
      <div
        role="status"
        className="flex h-screen flex-col items-center justify-center gap-3 p-6 text-center text-sm text-muted-foreground"
      >
        <p>
          The demo did not start. Reload the page. If it stays here, close other
          tabs of this demo, or try a normal window in another browser.
        </p>
        <Button variant="outline" onClick={() => window.location.reload()}>
          Reload
        </Button>
      </div>
    );
  }
  return (
    <div
      role="status"
      className="flex h-screen items-center justify-center p-6 text-center text-sm text-muted-foreground"
    >
      {state === "starting"
        ? "Starting the demo..."
        : "The demo needs service workers, and this browser blocks them. Try a normal window in another browser."}
    </div>
  );
}
