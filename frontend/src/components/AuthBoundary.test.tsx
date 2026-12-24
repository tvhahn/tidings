import "fake-indexeddb/auto";
import { screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { AuthBoundary } from "@/components/AuthBoundary";
import * as api from "@/lib/api";
import { LAST_GATE_KEY } from "@/lib/savedQueries";
import { renderWithProviders } from "@/test/render";
import type { HealthStatus } from "@/types/api";

const app = () => <AuthBoundary>{() => <p>the journal</p>}</AuthBoundary>;
const health = (auth_required: boolean) =>
  vi.spyOn(api, "fetchHealth").mockResolvedValue({ auth_required } as HealthStatus);

describe("AuthBoundary", () => {
  it("waits for the check on a first visit, then remembers the answer", async () => {
    health(false);
    renderWithProviders(app());
    expect(screen.queryByText("the journal")).not.toBeInTheDocument();
    expect(await screen.findByText("the journal")).toBeInTheDocument();
    expect(localStorage.getItem(LAST_GATE_KEY)).toBe("no-password");
  });

  it("opens at once on a return visit", () => {
    vi.spyOn(api, "fetchHealth").mockReturnValue(new Promise(() => {}));
    localStorage.setItem(LAST_GATE_KEY, "signed-in");
    renderWithProviders(app());
    expect(screen.getByText("the journal")).toBeInTheDocument();
  });

  it("closes the gate and forgets the data when the session has ended", async () => {
    health(true);
    vi.spyOn(globalThis, "fetch").mockResolvedValue(new Response(null, { status: 401 }));
    localStorage.setItem(LAST_GATE_KEY, "signed-in");
    const { queryClient } = renderWithProviders(app());
    queryClient.setQueryData(["journal", "2026-04"], { total: 12 });
    await waitFor(() => expect(screen.queryByText("the journal")).not.toBeInTheDocument());
    await waitFor(() => expect(localStorage.getItem(LAST_GATE_KEY)).toBeNull());
    expect(queryClient.getQueryData(["journal", "2026-04"])).toBeUndefined();
  });
});
