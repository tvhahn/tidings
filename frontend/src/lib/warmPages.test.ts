import { QueryClient } from "@tanstack/react-query";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { pageLoaders } from "@/config/pageLoaders";
import { queries } from "@/lib/queryConfigs";
import { warmPage, warmPagesWhenIdle } from "@/lib/warmPages";

const MONTH = "2026-03";

function clientWithSpy() {
  const client = new QueryClient();
  const prefetch = vi.spyOn(client, "prefetchQuery").mockResolvedValue(undefined);
  const keys = () => prefetch.mock.calls.map(([options]) => options.queryKey);
  return { client, prefetch, keys };
}

beforeEach(() => {
  vi.useFakeTimers();
  vi.stubGlobal("requestIdleCallback", (run: () => void) => setTimeout(run, 0));
  for (const path of ["/transactions", "/merchants"] as const) {
    vi.spyOn(pageLoaders, path).mockResolvedValue({} as never);
  }
});

afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

describe("warmPage", () => {
  it("readies a page's code and the data it opens with", async () => {
    const { client, keys } = clientWithSpy();
    await warmPage(client, "/transactions", MONTH);
    expect(pageLoaders["/transactions"]).toHaveBeenCalledOnce();
    expect(keys()).toEqual([queries.transactionsCombined(MONTH).queryKey]);
  });

  it("never throws, even when both halves fail", async () => {
    const { client, prefetch } = clientWithSpy();
    prefetch.mockRejectedValue(new Error("offline"));
    vi.mocked(pageLoaders["/transactions"]).mockRejectedValue(new Error("offline"));
    await expect(warmPage(client, "/transactions", MONTH)).resolves.toBeUndefined();
  });
});

describe("warmPagesWhenIdle", () => {
  it("readies the category list and every page, one at a time", async () => {
    const { client, keys } = clientWithSpy();
    warmPagesWhenIdle(client, ["/transactions", "/merchants"], MONTH);
    await vi.runAllTimersAsync();
    expect(keys()).toEqual([
      queries.categories().queryKey,
      queries.transactionsCombined(MONTH).queryKey,
      queries.merchantIntelligence(MONTH, 6).queryKey,
    ]);
  });

  it("stops when asked", async () => {
    const { client } = clientWithSpy();
    const stop = warmPagesWhenIdle(client, ["/transactions"], MONTH);
    stop();
    await vi.runAllTimersAsync();
    expect(pageLoaders["/transactions"]).not.toHaveBeenCalled();
  });

  it("does nothing when the browser asks sites to save data", async () => {
    vi.stubGlobal("navigator", { connection: { saveData: true } });
    const { client, prefetch } = clientWithSpy();
    warmPagesWhenIdle(client, ["/transactions"], MONTH);
    await vi.runAllTimersAsync();
    expect(prefetch).not.toHaveBeenCalled();
  });
});
