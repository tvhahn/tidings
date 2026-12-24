/** Pages that show one month and read it from `?month=`. */
export const MONTH_SCOPED_PATHS = new Set([
  "/",
  "/transactions",
  "/summary",
  "/insights",
  "/merchants",
]);

/**
 * Where opening `href` from the nav should land. A month picked on one page
 * carries over to the next page that shows a month; opening the page already on
 * screen goes back to the current month.
 *
 * `search` defaults to the address bar, because the router's own copy lags it
 * by a beat and a quick month step then page change would drop the month.
 */
export function pageHref(
  href: string,
  from: { pathname: string },
  search: string = window.location.search
): string {
  const month = new URLSearchParams(search).get("month");
  if (!month || href === from.pathname) return href;
  if (!MONTH_SCOPED_PATHS.has(href) || !MONTH_SCOPED_PATHS.has(from.pathname)) return href;
  return `${href}?month=${month}`;
}
