import { useQueryClient } from "@tanstack/react-query";
import { useCallback, useEffect } from "react";
import type { NavTab } from "@/config/navTabs";
import { isDemoPrefetchable } from "@/hooks/useDemoMode";
import { currentMonth } from "@/lib/format";
import { warmPage, warmPagesWhenIdle } from "@/lib/warmPages";

// Let the page that is on screen finish its own requests first.
const IDLE_PASS_DELAY_MS = 1000;

/**
 * Keeps the nav's pages ready. Returns handlers to spread on a nav control, so
 * pointing at or tabbing to it readies that page for the month in view.
 */
export function useWarmPages(navItems: NavTab[], month: string) {
  const queryClient = useQueryClient();
  const hrefs = navItems.filter((item) => item.active).map((item) => item.href);
  const hrefKey = hrefs.join(" ");

  useEffect(() => {
    let stop = () => {};
    const timer = window.setTimeout(() => {
      stop = warmPagesWhenIdle(queryClient, hrefKey.split(" "), currentMonth());
    }, IDLE_PASS_DELAY_MS);
    return () => {
      window.clearTimeout(timer);
      stop();
    };
  }, [queryClient, hrefKey]);

  return useCallback(
    (href: string) => {
      const warm = () => {
        if (isDemoPrefetchable(month)) void warmPage(queryClient, href, month);
      };
      return { onPointerEnter: warm, onPointerDown: warm, onFocus: warm };
    },
    [queryClient, month]
  );
}
