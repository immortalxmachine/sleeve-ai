import { BrowserRouter, Link, Route, Routes } from "react-router-dom";
import { ConnectionProvider } from "./hooks/useModelStatus";
import { AppLayout } from "./layouts/AppLayout";
import AnalyzePage from "./pages/AnalyzePage";
import DashboardPage from "./pages/DashboardPage";
import HistoryPage from "./pages/HistoryPage";
import ModelPage from "./pages/ModelPage";
import ResultPage from "./pages/ResultPage";
import SettingsPage from "./pages/SettingsPage";

function NotFound() {
  return (
    <div className="py-24 text-center">
      <p className="eyebrow mb-3">404</p>
      <h1 className="font-serif text-3xl text-ink">Page not found</h1>
      <p className="mt-2 text-sm text-muted">The page you are looking for does not exist.</p>
      <Link to="/" className="btn-primary mt-6">Back to overview</Link>
    </div>
  );
}

export default function App() {
  return (
    <BrowserRouter>
      <ConnectionProvider>
        <Routes>
          <Route element={<AppLayout />}>
            <Route index element={<DashboardPage />} />
            <Route path="analyze" element={<AnalyzePage />} />
            <Route path="results/:id" element={<ResultPage />} />
            <Route path="history" element={<HistoryPage />} />
            <Route path="model" element={<ModelPage />} />
            <Route path="settings" element={<SettingsPage />} />
            <Route path="*" element={<NotFound />} />
          </Route>
        </Routes>
      </ConnectionProvider>
    </BrowserRouter>
  );
}
