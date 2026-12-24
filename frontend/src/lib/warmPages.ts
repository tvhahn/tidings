/**
 * Get a page ready before it is opened: its code, and the data it opens with.
 *
 * Two callers: the nav, when a pointer or focus lands on a link (`warmPage`),
 * and an idle pass after startup that readies every page in the nav one at a
 * time (`warmPagesWhenIdle`). By the time a page is clicked there is normally
 * nothing left to wait for.
 */

import type { FetchQueryOptions, QueryClient, QueryKey } from "@tanstack/react-query";
import { loadSettingsPages, pageLoaders } from "@/config/pageLoaders";
import { prefetchJournalMonth } from "@/hooks/usePrefetchJournalMonth";
import { currentYear } from "@/lib/format";
import { queries } from "@/lib/queryConfigs";

type Warm = (queryClient: QueryClient, month: string) => Promise<unknown>;

/** Runs a query factory's request now, unless a fresh copy is already cached. */
function fetchAhead<T, K extends QueryKey>(
  queryClient: QueryClient,
  { queryKey, queryFn, staleTime }: FetchQueryOptions<T, Error, T, K>
) {
  // The options come from a queries.* factory; only its page-facing extras are dropped.
  return queryClient.prefetchQuery({
    // eslint-disable-next-line no-restricted-syntax
    queryKey,
    ...(queryFn !== undefined && { queryFn }),
    ...(staleTime !== undefined && { staleTime }),
  });
}

/** What each page asks for on opening. Pages not listed have nothing to fetch. */
const pageData: Record<string, Warm> = {
  "/": async (qc, month) => prefetchJournalMonth(qc, month),
  "/transactions": (qc, month) => fetchAhead(qc, queries.transactionsCombined(month)),
  "/summary": (qc, month) =>
    Promise.all([
      fetchAhead(qc, queries.summary(month)),
      fetchAhead(qc, queries.trend(6, month)),
      fetchAhead(qc, queries.categoryGroups(currentYear())),
    ]),
  "/budgets": (qc) =>
    Promise.all([
      fetchAhead(qc, queries.budgetConfig(currentYear())),
      fetchAhead(qc, queries.budgetStatus(currentYear())),
    ]),
  "/insights": (qc, month) =>
    Promise.all([
      fetchAhead(qc, queries.savedInsightsList(month)),
      fetchAhead(qc, queries.insightsContext(month)),
    ]),
  "/merchants": (qc, month) => fetchAhead(qc, queries.merchantIntelligence(month, 6)),
  "/income-statement": (qc) => fetchAhead(qc, queries.incomeStatement(currentYear())),
  "/statements": (qc) => fetchAhead(qc, { ...queries.statements(), staleTime: 60_000 }),
  "/tax": (qc) => fetchAhead(qc, queries.taxPack(currentYear())),
  "/categorize": (qc) => fetchAhead(qc, queries.overrideSuggestions()),
  "/settings": () => loadSettingsPages(),
};

/** Ready one page. Best effort: a failure here surfaces when the page is opened. */
export async function warmPage(queryClient: QueryClient, href: string, month: string) {
  const load = pageLoaders[href as keyof typeof pageLoaders] as
    (() => Promise<unknown>) | undefined;
  await Promise.allSettled([load?.(), pageData[href]?.(queryClient, month)]);
}

const whenIdle = (run: () => void) =>
  "requestIdleCallback" in window
    ? window.requestIdleCallback(run, { timeout: 2000 })
    : setTimeout(run, 200);

/**
 * Ready every page in `hrefs`, one at a time and only in idle moments, so it
 * never competes with what is on screen. Skipped when the browser asks sites to
 * save data. Returns a function that stops the pass.
 */
export function warmPagesWhenIdle(queryClient: QueryClient, hrefs: string[], month: string) {
  let stopped = false;
  const connection = (navigator as { connection?: { saveData?: boolean } }).connection;
  if (connection?.saveData) return () => {};
  // The category list opens from every page, so it goes first.
  whenIdle(() => void fetchAhead(queryClient, queries.categories()));
  const next = (index: number) => {
    const href = hrefs[index];
    if (stopped || href === undefined) return;
    whenIdle(() => {
      if (stopped) return;
      void warmPage(queryClient, href, month).then(() => next(index + 1));
    });
  };
  next(0);
  return () => {
    stopped = true;
  };
}
