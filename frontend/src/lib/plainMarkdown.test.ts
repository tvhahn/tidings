import { describe, expect, it } from "vitest";
import { parsePlainMarkdown } from "@/lib/plainMarkdown";

describe("parsePlainMarkdown", () => {
  it("splits paragraphs and keeps bold and italic", () => {
    expect(parsePlainMarkdown("A **$42.10** stop, *quiet*.\n\nThen home.")).toEqual([
      [
        { text: "A ", mark: null },
        { text: "$42.10", mark: "strong" },
        { text: " stop, ", mark: null },
        { text: "quiet", mark: "em" },
        { text: ".", mark: null },
      ],
      [{ text: "Then home.", mark: null }],
    ]);
  });

  it.each([
    ["heading", "## Tuesday"],
    ["list", "Two stops:\n- coffee\n- gas"],
    ["numbered list", "1. coffee"],
    ["link", "See [this](https://example.com)"],
    ["bare url", "See https://example.com"],
    ["code", "Paid `cash`"],
    ["unbalanced marker", "A 2 * 3 thing"],
    ["strikethrough", "~~old~~"],
  ])("leaves a %s to the full parser", (_name, source) => {
    expect(parsePlainMarkdown(source)).toBeNull();
  });

  it("does not mistake ordinary prose for markup", () => {
    expect(parsePlainMarkdown("Mid-month, $1,200 - mostly rent (as usual).")).not.toBeNull();
  });
});
