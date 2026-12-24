/** Second key of the `G then …` pair that opens each page. */
export const PAGE_KEYS: Record<string, string> = {
  "/": "j",
  "/transactions": "t",
  "/summary": "s",
  "/budgets": "b",
  "/insights": "i",
  "/merchants": "m",
  "/income-statement": "n",
  "/statements": "d",
  "/tax": "x",
  "/categorize": "c",
  "/needs-review": "r",
  "/settings": ",",
};

/** Everything but the pages, in the order the shortcuts list shows it. */
export const SHORTCUT_GROUPS: { heading: string; items: { keys: string[]; label: string }[] }[] = [
  {
    heading: "Anywhere",
    items: [
      { keys: ["/"], label: "Search" },
      { keys: ["["], label: "Previous month or year" },
      { keys: ["]"], label: "Next month or year" },
      { keys: ["?"], label: "Show this list" },
    ],
  },
  {
    heading: "Transactions",
    items: [
      { keys: ["J"], label: "Next row" },
      { keys: ["K"], label: "Previous row" },
      { keys: ["C"], label: "Change category" },
      { keys: ["X"], label: "Select row" },
    ],
  },
];
