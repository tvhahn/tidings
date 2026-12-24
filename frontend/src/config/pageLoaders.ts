/**
 * How to load each page's code. App.tsx wraps these in React.lazy; the page
 * warmer (lib/warmPages) calls them ahead of a click. Calling one twice is free:
 * the browser keeps a module once it has it.
 */
export const pageLoaders = {
  "/transactions": () => import("@/pages/TransactionsPage"),
  "/transactions/trash": () => import("@/pages/TransactionsTrashPage"),
  "/summary": () => import("@/pages/SummaryPage"),
  "/budgets": () => import("@/pages/BudgetPage"),
  "/budgets/edit": () => import("@/pages/BudgetEditPage"),
  "/insights": () => import("@/pages/InsightsPage"),
  "/merchants": () => import("@/pages/MerchantsPage"),
  "/income-statement": () => import("@/pages/IncomeStatementPage"),
  "/statements": () => import("@/pages/StatementsPage"),
  "/tax": () => import("@/pages/TaxPage"),
  "/categorize": () => import("@/pages/CategorizePage"),
  "/needs-review": () => import("@/pages/NeedsReviewPage"),
  "/settings": () => import("@/pages/settings/SettingsLayout"),
} as const;

export const loadSettingsPages = () => import("@/pages/settings/pages");
