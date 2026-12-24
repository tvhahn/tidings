/**
 * Saved query cache: what the dashboard paints from before the network answers.
 *
 * The last-seen server data is kept in IndexedDB. On the next open it is loaded
 * *before* the first render, so the app appears with its numbers in place, and
 * every restored query is marked stale so the page it's on confirms with the
 * server straight away.
 */

import { dehydrate, hydrate, type Query, type QueryClient } from "@tanstack/react-query";

const DB_NAME = "tidings";
const STORE = "saved-queries";
const RECORD = "latest";

// Bump whenever a saved response shape changes, so a cache written by an older
// build is discarded instead of rendered.
const SHAPE_VERSION = 5;

const MAX_AGE_MS = 24 * 60 * 60 * 1000;
const SAVE_DELAY_MS = 1000;
// If storage is slow or wedged, starting without it beats waiting for it.
const RESTORE_BUDGET_MS = 250;

/** Safe to show a day later: slow-moving, or labelled with the period it covers. */
const KEPT_FOR_A_DAY = new Set([
  "summary",
  "trend",
  "categories",
  "categoryGroups",
  "categoryIcons",
  "config",
  "insights-list",
  "insights-content",
]);

/**
 * Only ever restored on the day it was fetched. These read as "right now", and a
 * snapshot from two days ago misleads even for the moment before it refreshes.
 */
const KEPT_UNTIL_MIDNIGHT = new Set([
  "journal",
  "journal-summaries",
  "transactions-combined",
  "attention",
  "budgetConfig",
  "budgetStatus",
  "incomeStatement",
  "merchant-intelligence",
  "overrideSuggestions",
  "statements",
]);

interface SavedRecord {
  version: number;
  state: unknown;
}

const sameDay = (a: number, b: number) => new Date(a).toDateString() === new Date(b).toDateString();

/** Whether a query's data may be restored at `now`. */
export function isRestorable(queryKey: readonly unknown[], updatedAt: number, now: number) {
  const prefix = queryKey[0];
  if (typeof prefix !== "string") return false;
  if (KEPT_FOR_A_DAY.has(prefix)) return now - updatedAt < MAX_AGE_MS;
  return KEPT_UNTIL_MIDNIGHT.has(prefix) && sameDay(updatedAt, now);
}

function openStore(mode: IDBTransactionMode): Promise<IDBObjectStore> {
  return new Promise((resolve, reject) => {
    const request = indexedDB.open(DB_NAME, 1);
    request.onupgradeneeded = () => request.result.createObjectStore(STORE);
    request.onerror = () => reject(request.error ?? new Error("IndexedDB unavailable"));
    request.onsuccess = () => {
      const transaction = request.result.transaction(STORE, mode);
      transaction.oncomplete = () => request.result.close();
      resolve(transaction.objectStore(STORE));
    };
  });
}

async function run<T>(mode: IDBTransactionMode, act: (s: IDBObjectStore) => IDBRequest<T>) {
  const request = act(await openStore(mode));
  return new Promise<T>((resolve, reject) => {
    request.onsuccess = () => resolve(request.result);
    request.onerror = () => reject(request.error ?? new Error("IndexedDB request failed"));
  });
}

function snapshot(queryClient: QueryClient): SavedRecord {
  const now = Date.now();
  const state = dehydrate(queryClient, {
    shouldDehydrateMutation: () => false,
    shouldDehydrateQuery: (query: Query) =>
      query.state.status === "success" &&
      isRestorable(query.queryKey, query.state.dataUpdatedAt, now),
  });
  return { version: SHAPE_VERSION, state };
}

/** Load saved data into the client. Never throws and never waits past its budget. */
export async function restoreSavedQueries(queryClient: QueryClient): Promise<void> {
  const load = async () => {
    const record = await run<SavedRecord | undefined>("readonly", (s) => s.get(RECORD));
    if (record?.version !== SHAPE_VERSION) return;
    const now = Date.now();
    hydrate(queryClient, record.state);
    for (const query of queryClient.getQueryCache().getAll()) {
      if (!isRestorable(query.queryKey, query.state.dataUpdatedAt, now)) {
        queryClient.removeQueries({ queryKey: query.queryKey, exact: true });
      }
    }
    // A saved briefing never changes; everything else is confirmed on sight.
    await queryClient.invalidateQueries({
      predicate: (query) => query.queryKey[0] !== "insights-content",
    });
  };
  const budget = new Promise<void>((resolve) => setTimeout(resolve, RESTORE_BUDGET_MS));
  await Promise.race([load().catch(() => {}), budget]);
}

/** Keep the saved copy current: shortly after changes settle, and on leaving. */
export function keepQueriesSaved(queryClient: QueryClient): void {
  let timer: number | undefined;
  const save = () => {
    window.clearTimeout(timer);
    timer = undefined;
    run("readwrite", (s) => s.put(snapshot(queryClient), RECORD)).catch(() => {});
  };
  queryClient.getQueryCache().subscribe((event) => {
    if (event.type !== "updated" || event.action.type !== "success") return;
    timer ??= window.setTimeout(save, SAVE_DELAY_MS);
  });
  document.addEventListener("visibilitychange", () => {
    if (document.visibilityState === "hidden" && timer !== undefined) save();
  });
}

/** Set while this browser is allowed in; lets a return visit skip the login check's wait. */
export const LAST_GATE_KEY = "auth.lastGate";

/** Forget everything, in memory and on disk. Runs on sign-out and whenever the login gate shows. */
export async function forgetSavedQueries(queryClient: QueryClient): Promise<void> {
  localStorage.removeItem(LAST_GATE_KEY);
  queryClient.clear();
  await run("readwrite", (s) => s.clear()).catch(() => {});
}
