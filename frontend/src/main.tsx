import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter } from "react-router-dom";
import { Toaster } from "@/components/ui/sonner";
import { isDemoMode } from "@/hooks/useDemoMode";
import { keepQueriesSaved, restoreSavedQueries } from "@/lib/savedQueries";
import App from "./App.tsx";
import "./index.css";

const ONE_DAY_MS = 1000 * 60 * 60 * 24;

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      refetchOnWindowFocus: true,
      refetchOnReconnect: true,
      // Long enough that saved entries (see lib/savedQueries) outlive a session
      // that never opened their page.
      gcTime: ONE_DAY_MS,
      // Note: React Query v5 already tracks accessed props by default (the old
      // `notifyOnChangeProps: 'tracked'` was removed), so consumers only
      // re-render on fields they actually read — no extra config needed.
    },
  },
});

const rootEl = document.getElementById("root");
if (!rootEl) throw new Error("Root element #root not found");
const root = createRoot(rootEl);

async function start() {
  // The static demo reads bundled fixtures; it has nothing worth saving.
  if (!isDemoMode()) {
    localStorage.removeItem("rq-cache-v1"); // the cache's previous home
    await restoreSavedQueries(queryClient);
    keepQueriesSaved(queryClient);
  }
  root.render(
    <StrictMode>
      <QueryClientProvider client={queryClient}>
        <BrowserRouter
          basename={import.meta.env.PROD && import.meta.env.MODE === "demo" ? "/demo" : "/"}
        >
          <App />
          <Toaster />
        </BrowserRouter>
      </QueryClientProvider>
    </StrictMode>
  );
}

void start();
