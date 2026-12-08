import { NavLink, Navigate, Route, Routes } from "react-router-dom";
import { PageHeader } from "../../components/ui";
import { useI18n } from "../../i18n";
import { useCan } from "../../lib/session";
import DepartmentsAdmin from "./Departments";
import JobsAdmin from "./Jobs";
import LogsAdmin from "./Logs";
import PortalsAdmin from "./Portals";
import ReportsCatalogAdmin from "./ReportsCatalog";
import RolesAdmin from "./Roles";
import UserDetail from "./UserDetail";
import UsersAdmin from "./Users";

export default function AdminPage() {
  const { t } = useI18n();
  const can = useCan();
  const sections = [
    { path: "users", label: t("admin.users"), perm: "admin.users.view", el: <UsersAdmin /> },
    { path: "roles", label: t("admin.roles"), perm: "admin.users.view", el: <RolesAdmin /> },
    { path: "departments", label: "Departments", perm: "admin.users.view", el: <DepartmentsAdmin /> },
    { path: "portals", label: t("admin.portals"), perm: "portals.manage", el: <PortalsAdmin /> },
    { path: "reports", label: "Reports catalog", perm: "reports.manage", el: <ReportsCatalogAdmin /> },
    { path: "logs", label: t("admin.logs"), perm: "admin.audit.view", el: <LogsAdmin /> },
    { path: "jobs", label: t("admin.jobs"), perm: "admin.jobs.view", el: <JobsAdmin /> },
  ].filter((s) => can(s.perm));

  return (
    <div>
      <PageHeader title={t("admin.title")} />
      <nav aria-label="Admin sections" className="flex gap-1 mb-4 overflow-x-auto overflow-y-hidden" style={{ borderBottom: "1px solid var(--border)" }}>
        {sections.map((s) => (
          <NavLink
            key={s.path}
            to={`/admin/${s.path}`}
            className="px-3 py-2 -mb-px whitespace-nowrap no-underline"
            style={({ isActive }) => ({
              borderBottom: `2px solid ${isActive ? "var(--brand)" : "transparent"}`,
              color: isActive ? "var(--text)" : "var(--text-2)",
              fontWeight: isActive ? 600 : 500,
              minHeight: 40,
            })}
          >
            {s.label}
          </NavLink>
        ))}
      </nav>
      <Routes>
        {sections.map((s) => (
          <Route key={s.path} path={s.path} element={s.el} />
        ))}
        {can("admin.users.view") && <Route path="users/:id" element={<UserDetail />} />}
        <Route path="audit" element={<Navigate to="/admin/logs" replace />} />
        <Route path="*" element={sections[0] ? <Navigate to={`/admin/${sections[0].path}`} replace /> : <p className="muted">{t("common.no_access")}</p>} />
      </Routes>
    </div>
  );
}
