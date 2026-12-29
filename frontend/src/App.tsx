import { lazy, Suspense } from "react";
import { Navigate, Route, Routes } from "react-router-dom";

import AppLayout from "./layouts/AppLayout";
import { ToastProvider } from "./hooks/useToast";
import LoadingState from "./components/ui/LoadingState";

const AnalyticsPage = lazy(() => import("./pages/AnalyticsPage"));
const ModelComparisonPage = lazy(() => import("./pages/ModelComparisonPage"));
const ExperimentsPage = lazy(() => import("./pages/ExperimentsPage"));
const DashboardPage = lazy(() => import("./pages/DashboardPage"));
const DatasetsPage = lazy(() => import("./pages/DatasetsPage"));
const DocumentsPage = lazy(() => import("./pages/DocumentsPage"));
const EvaluationPage = lazy(() => import("./pages/EvaluationPage"));
const RagChatPage = lazy(() => import("./pages/RagChatPage"));
const SettingsPage = lazy(() => import("./pages/SettingsPage"));

export default function App() {
  return (
    <ToastProvider>
      <Suspense fallback={<LoadingState label="Loading workspace..." />}>
        <Routes>
          <Route element={<AppLayout />}>
            <Route index element={<DashboardPage />} />
            <Route path="documents" element={<DocumentsPage />} />
            <Route path="rag-chat" element={<RagChatPage />} />
            <Route path="evaluation" element={<EvaluationPage />} />
            <Route path="datasets" element={<DatasetsPage />} />
            <Route path="comparisons" element={<ModelComparisonPage />} />
            <Route path="experiments" element={<ExperimentsPage />} />
            <Route path="analytics" element={<AnalyticsPage />} />
            <Route path="settings" element={<SettingsPage />} />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Route>
        </Routes>
      </Suspense>
    </ToastProvider>
  );
}
