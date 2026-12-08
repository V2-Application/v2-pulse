import { useQuery } from "@tanstack/react-query";
import { lazy, Suspense, useEffect } from "react";
import { Navigate, Route, Routes, useLocation, useNavigate } from "react-router-dom";
import { ApiError, onUnauthorized } from "./api/client";
import { me as meApi } from "./api/endpoints";
import { Shell } from "./components/Shell";
import { ErrorState, Spinner } from "./components/ui";
import { useI18n } from "./i18n";
import { SessionProvider } from "./lib/session";
import { logView } from "./lib/track";
import LoginPage from "./pages/Login";
import HomePage from "./pages/Home";
import PortalsPage from "./pages/Portals";

// Less-used pages load on demand so the store-phone first load stays small.
const StoresPage = lazy(() => import("./pages/Stores"));
const ReportsPage = lazy(() => import("./pages/reports/Library"));
const ControlTowerPage = lazy(() => import("./pages/ControlTower"));
const DataPage = lazy(() => import("./pages/Data"));
const AdminPage = lazy(() => import("./pages/admin/Admin"));
const MyActivityPage = lazy(() => import("./pages/MyActivity"));

function loginPath(loc: { pathname: string; search: string }) {
  const next = loc.pathname + loc.search;
  return next && next !== "/" ? `/login?next=${encodeURIComponent(next)}` : "/login";
}

function Authed() {
  const loc = useLocation();
  const navigate = useNavigate();
  const { setLang, lang } = useI18n();
  const q = useQuery({ queryKey: ["me"], queryFn: () => meApi.get(true), retry: false, staleTime: 5 * 60_000 });

  useEffect(() => {
    onUnauthorized(() => {
      if (!window.location.pathname.startsWith("/login")) navigate(loginPath(window.location), { replace: true });
    });
  }, [navigate]);

  useEffect(() => {
    if (q.data?.lang && q.data.lang !== lang) setLang(q.data.lang);
    // Only on first load; afterwards the user's toggle wins.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [q.data?.user.id]);

  // Page-view log on every route change once signed in (API calls are logged server-side).
  useEffect(() => {
    if (!q.data) return;
    const id = window.setTimeout(() => logView(loc.pathname + loc.search, document.title), 50);
    return () => window.clearTimeout(id);
  }, [loc.pathname, loc.search, q.data]);

  if (q.isLoading) return <Spinner />;
  if (q.error instanceof ApiError && q.error.status === 401) return <Navigate to={loginPath(loc)} replace />;
  if (q.error || !q.data) return <div className="p-6"><ErrorState error={q.error} onRetry={() => q.refetch()} /></div>;

  const allowed = new Set(q.data.nav.map((n) => n.path));
  const guard = (path: string, el: JSX.Element) => (allowed.has(path) || path === "/" ? el : <ErrorState error={new ApiError({ title: "Not allowed", status: 403 })} />);

  return (
    <SessionProvider me={q.data}>
      <Shell>
        <Suspense fallback={<Spinner />}>
          <Routes>
            <Route path="/" element={<HomePage />} />
            <Route path="/portals" element={guard("/portals", <PortalsPage />)} />
            <Route path="/reports/*" element={guard("/reports", <ReportsPage />)} />
            <Route path="/stores" element={guard("/stores", <StoresPage />)} />
            <Route path="/control-tower/*" element={guard("/control-tower", <ControlTowerPage />)} />
            <Route path="/data" element={guard("/data", <DataPage />)} />
            <Route path="/admin/*" element={guard("/admin", <AdminPage />)} />
            <Route path="/me/activity" element={<MyActivityPage />} />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </Suspense>
      </Shell>
    </SessionProvider>
  );
}

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route path="/*" element={<Authed />} />
    </Routes>
  );
}
