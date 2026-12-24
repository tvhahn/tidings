import { describe, expect, it } from "vitest";
import { pageHref } from "@/lib/pageMonth";

const from = (pathname: string, search = "?month=2026-01") => [{ pathname }, search] as const;

describe("pageHref", () => {
  it("carries a picked month to the next month page", () => {
    expect(pageHref("/summary", ...from("/transactions"))).toBe("/summary?month=2026-01");
    expect(pageHref("/", ...from("/summary"))).toBe("/?month=2026-01");
  });
  it("drops every other parameter", () => {
    expect(pageHref("/summary", ...from("/transactions", "?month=2026-01&q=x&from=2025-02"))).toBe(
      "/summary?month=2026-01"
    );
  });
  it("goes to the current month when nothing was picked or the page is already open", () => {
    expect(pageHref("/summary", ...from("/transactions", ""))).toBe("/summary");
    expect(pageHref("/summary", ...from("/summary"))).toBe("/summary");
  });
  it("leaves pages without a month alone", () => {
    expect(pageHref("/budgets", ...from("/summary"))).toBe("/budgets");
    expect(pageHref("/summary", ...from("/budgets"))).toBe("/summary");
  });
});
