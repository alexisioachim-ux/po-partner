// Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
// The portal's entry: the query cache, the last visit, the toast, then the routes.
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter, Navigate, Route, Routes } from "react-router";

import { Shell } from "./components/Shell";
import { ToastProvider } from "./components/Toast";
import { BacklogScreen } from "./screens/backlog/BacklogScreen";
import { DashboardScreen } from "./screens/dashboard/DashboardScreen";
import { StoryScreen } from "./screens/story/StoryScreen";
import "./styles.css";
import { VisitProvider } from "./visit";

const queries = new QueryClient({
  defaultOptions: { queries: { retry: 1, refetchOnWindowFocus: true, staleTime: 2_000 } },
});

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <QueryClientProvider client={queries}>
      <VisitProvider>
        <ToastProvider>
          <BrowserRouter>
            <Routes>
              <Route element={<Shell />}>
                <Route index element={<DashboardScreen />} />
                <Route path="backlog" element={<BacklogScreen />} />
                <Route path="backlog/:featureId" element={<BacklogScreen />} />
                <Route path="backlog/:featureId/story" element={<StoryScreen />} />
                <Route path="*" element={<Navigate to="/" replace />} />
              </Route>
            </Routes>
          </BrowserRouter>
        </ToastProvider>
      </VisitProvider>
    </QueryClientProvider>
  </StrictMode>,
);
