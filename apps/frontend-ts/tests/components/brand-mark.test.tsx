import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { BrandMark } from "@/components/layout/BrandMark";

describe("BrandMark", () => {
  it("uses the small radar at 47 px", () => {
    render(<BrandMark size={47} />);

    const mark = screen.getByTestId("brand-mark-svg");
    expect(mark.querySelector("circle")?.getAttribute("r")).toBe("80");
  });

  it("uses the full radar at 48 px", () => {
    render(<BrandMark size={48} />);

    const mark = screen.getByTestId("brand-mark-svg");
    expect(mark.querySelectorAll("circle")).toHaveLength(7);
  });

  it("marks the sweep for cinematic motion", () => {
    render(<BrandMark size={48} />);

    expect(document.querySelector(".brand-mark-sweep")).not.toBeNull();
  });
});
