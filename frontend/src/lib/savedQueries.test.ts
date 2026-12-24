import "fake-indexeddb/auto";
import { QueryClient } from "@tanstack/react-query";
import { describe, expect, it, vi } from "vitest";
import {
  forgetSavedQueries,
  isRestorable,
  keepQueriesSaved,
  LAST_GATE_KEY,
  restoreSavedQueries,
} from "@/lib/savedQueries";

const NOW = new Date(2026, 3, 30, 9).getTime();
const HOUR = 60 * 60 * 1000;

const leaveTab = () => {
  vi.spyOn(document, "visibilityState", "get").mockReturnValue("hidden");
  document.dispatchEvent(new Event("visibilitychange"));
};

describe("isRestorable", () => {
  it("drops yesterday's journal but keeps yesterday's summary", () => {
    const lastNight = NOW - 10 * HOUR;
    expect(isRestorable(["journal", "2026-04"], lastNight, NOW)).toBe(false);
    expect(isRestorable(["summary", "2026-04"], lastNight, NOW)).toBe(true);
    expect(isRestorable(["journal", "2026-04"], NOW - HOUR, NOW)).toBe(true);
  });

  it("drops anything over a day old and anything not listed", () => {
    expect(isRestorable(["summary", "2026-04"], NOW - 25 * HOUR, NOW)).toBe(false);
    expect(isRestorable(["transactionDetail", "a", "b"], NOW, NOW)).toBe(false);
  });
});

describe("saving and restoring", () => {
  it("brings data back marked stale, and forgets it on sign-out", async () => {
    const first = new QueryClient();
    keepQueriesSaved(first);
    await first.fetchQuery({ queryKey: ["journal", "2026-04"], queryFn: () => ({ total: 12 }) });
    await first.fetchQuery({ queryKey: ["transactionDetail", "x"], queryFn: () => "raw email" });
    leaveTab();

    const second = new QueryClient();
    await vi.waitFor(async () => {
      await restoreSavedQueries(second);
      expect(second.getQueryData(["journal", "2026-04"])).toEqual({ total: 12 });
    });
    expect(second.getQueryState(["journal", "2026-04"])?.isInvalidated).toBe(true);
    expect(second.getQueryData(["transactionDetail", "x"])).toBeUndefined();

    localStorage.setItem(LAST_GATE_KEY, "signed-in");
    await forgetSavedQueries(second);
    expect(localStorage.getItem(LAST_GATE_KEY)).toBeNull();
    const third = new QueryClient();
    await restoreSavedQueries(third);
    expect(third.getQueryCache().getAll()).toHaveLength(0);
  });
});
