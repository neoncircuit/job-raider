"use client";

import { useEffect, useRef, useState } from "react";
import { ChevronDown, AlertCircle } from "lucide-react";
import { cn } from "@/lib/utils/cn";
import { sourceLabel } from "@/lib/utils/constants";
import { Button } from "@/components/ui/button";

interface SourceSelectorProps {
  /** Available source options. */
  available: string[];
  /** Currently selected sources. */
  selected: string[];
  /** Called when the selection changes. */
  onChange: (selected: string[]) => void;
  /** True while the source list loads from the backend. */
  isLoading?: boolean;
  /** True when the source list could not be loaded. */
  loadError?: boolean;
  /** Load the source list again after an error. */
  onRetry?: () => void;
}

/**
 * The text on the selector button.
 *
 * @param state - Load state and selection counts.
 * @returns The button text.
 */
function triggerText(state: {
  isLoading: boolean;
  loadError: boolean;
  noneSelected: boolean;
  allSelected: boolean;
  count: number;
}): string {
  if (state.isLoading) return "Loading sources...";
  if (state.loadError) return "Sources unavailable";
  if (state.noneSelected) return "No sources";
  return state.allSelected ? "All sources" : `${state.count} selected`;
}

/**
 * Multi-select dropdown for choosing job sources.
 *
 * Keyboard accessible with Escape to close and focus returned to the trigger.
 * While the list loads, or after it fails, the button is disabled and says
 * so, and a failed list offers Retry.
 */
export function SourceSelector({
  available,
  selected,
  onChange,
  isLoading = false,
  loadError = false,
  onRetry,
}: SourceSelectorProps) {
  const [open, setOpen] = useState(false);
  const triggerRef = useRef<HTMLButtonElement>(null);
  const panelRef = useRef<HTMLDivElement>(null);
  const panelId = "source-selector-panel";

  useEffect(() => {
    function handleKeyDown(event: KeyboardEvent) {
      if (event.key === "Escape") {
        setOpen(false);
        triggerRef.current?.focus();
      }
    }

    function handleClickOutside(event: MouseEvent) {
      const target = event.target as Node;
      if (
        open &&
        panelRef.current &&
        !panelRef.current.contains(target) &&
        !triggerRef.current?.contains(target)
      ) {
        setOpen(false);
      }
    }

    if (open) {
      document.addEventListener("keydown", handleKeyDown);
      document.addEventListener("mousedown", handleClickOutside);
      return () => {
        document.removeEventListener("keydown", handleKeyDown);
        document.removeEventListener("mousedown", handleClickOutside);
      };
    }
  }, [open]);

  const toggleSource = (source: string) => {
    const next = selected.includes(source)
      ? selected.filter((s) => s !== source)
      : [...selected, source];
    onChange(next);
  };

  const allSelected =
    available.length > 0 && selected.length === available.length;
  const noneSelected = selected.length === 0;
  const unavailable = isLoading || loadError;
  const showWarning = noneSelected && !unavailable;
  const text = triggerText({
    isLoading,
    loadError,
    noneSelected,
    allSelected,
    count: selected.length,
  });

  return (
    <div className="relative">
      <Button
        ref={triggerRef}
        type="button"
        variant="outline"
        role="combobox"
        aria-expanded={open}
        aria-haspopup="listbox"
        aria-controls={open ? panelId : undefined}
        aria-label={`Sources: ${text}`}
        disabled={unavailable}
        onClick={() => setOpen((v) => !v)}
        className={cn(
          "w-40 justify-between text-xs font-normal",
          showWarning && "border-warning/50 bg-warning/10 text-warning",
        )}
      >
        <span className="flex items-center gap-1 truncate">
          {showWarning && <AlertCircle className="h-3 w-3" />}
          {text}
        </span>
        <ChevronDown className="h-3.5 w-3.5 opacity-70" />
      </Button>

      {loadError && (
        <p className="mt-1 text-xs text-muted-foreground">
          Could not load the source list.{" "}
          {onRetry && (
            <button
              type="button"
              onClick={onRetry}
              className="underline hover:text-foreground"
            >
              Retry
            </button>
          )}
        </p>
      )}

      {open && !unavailable && (
        <div
          ref={panelRef}
          id={panelId}
          role="listbox"
          aria-multiselectable="true"
          className="absolute z-50 mt-1 w-56 rounded-md border border-border bg-card p-2 shadow-lg"
        >
          <div className="mb-2 flex items-center justify-between border-b border-border pb-2">
            <button
              type="button"
              onClick={() => onChange([...available])}
              className="text-xs text-primary hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary rounded px-1"
            >
              Select all
            </button>
            <button
              type="button"
              onClick={() => onChange([])}
              className="text-xs text-muted-foreground hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary rounded px-1"
            >
              Clear
            </button>
          </div>
          <div className="max-h-48 overflow-y-auto space-y-1">
            {available.map((source) => {
              const checked = selected.includes(source);
              const label = sourceLabel(source);
              return (
                <label
                  key={source}
                  role="option"
                  aria-selected={checked}
                  className="flex cursor-pointer items-center gap-2 rounded px-2 py-1 text-xs hover:bg-muted focus-within:ring-2 focus-within:ring-primary"
                >
                  <input
                    type="checkbox"
                    checked={checked}
                    onChange={() => toggleSource(source)}
                    className="h-3.5 w-3.5 accent-primary rounded border-border"
                    aria-label={label}
                  />
                  <span className="text-foreground">{label}</span>
                </label>
              );
            })}
          </div>
        </div>
      )}
    </div>
  );
}
