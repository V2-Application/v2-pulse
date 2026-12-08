import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { home as homeApi } from "../api/endpoints";
import { Icon } from "../components/Icon";
import { PortalCard } from "../components/PortalCard";
import { AsOf, Card, ErrorState, FreshnessBadge, Spinner, StatusBadge } from "../components/ui";
import { useI18n } from "../i18n";
import { fmtNum } from "../lib/format";
import { useMe } from "../lib/session";

const CT_ORDER = ["FAILED", "STALE", "WARN", "SUSPENDED", "RUNNING", "OK", "UNMONITORED"];

function greeting(): string {
  const h = Number(new Intl.DateTimeFormat("en-GB", { timeZone: "Asia/Kolkata", hour: "2-digit", hour12: false }).format(new Date()));
  return h < 12 ? "Good morning" : h < 17 ? "Good afternoon" : "Good evening";
}

export default function HomePage() {
  const { t, lang } = useI18n();
  const me = useMe();
  const q = useQuery({ queryKey: ["home"], queryFn: homeApi.get, refetchInterval: 5 * 60_000 });
  const canPortals = me.nav.some((n) => n.path === "/portals");

  if (q.isLoading) return <Spinner />;
  if (q.isError || !q.data) return <ErrorState error={q.error} onRetry={() => q.refetch()} />;
  const h = q.data;

  return (
    <div className="flex flex-col gap-4">
      <div>
        <h1 className="text-xl font-semibold m-0">
          {lang === "hi" ? t("home.greeting") : greeting()}, {h.greeting_name}
        </h1>
        <p className="muted m-0 mt-1">
          {me.user.designation ? `${me.user.designation} · ` : ""}
          {h.my_scope.label}
        </p>
      </div>

      <div className="grid gap-4 lg:grid-cols-3">
        <Card title={t("home.alerts")} className="lg:col-span-2">
          {h.alerts.length === 0 ? (
            <p className="m-0 flex items-center gap-2" style={{ color: "var(--ok)" }}>
              <Icon name="check" /> {t("home.no_alerts")}
            </p>
          ) : (
            <ul className="list-none m-0 p-0 flex flex-col gap-2">
              {h.alerts.map((a, i) => (
                <li key={i} className="flex items-start gap-3 p-3 rounded-md" style={{ background: a.severity === "red" ? "var(--bad-soft)" : "var(--warn-soft)" }}>
                  <span style={{ color: a.severity === "red" ? "var(--bad)" : "var(--warn)" }} className="mt-0.5">
                    <Icon name="alert" label={a.severity === "red" ? "Critical" : "Warning"} />
                  </span>
                  <div className="min-w-0 flex-1">
                    <div className="font-semibold">{a.title}</div>
                    {a.detail && <div className="text-[13px]" style={{ color: "var(--text-2)" }}>{a.detail}</div>}
                  </div>
                  {a.link && (
                    <Link to={a.link} className="text-[13px] whitespace-nowrap">
                      View
                    </Link>
                  )}
                </li>
              ))}
            </ul>
          )}
        </Card>

        <Card title={t("home.scope")}>
          <div className="text-3xl font-semibold num">{fmtNum(h.my_scope.store_count)}</div>
          <div className="muted">stores in scope</div>
          <div className="mt-2 text-[13px]">{h.my_scope.label}</div>
          {me.nav.some((n) => n.path === "/stores") && (
            <Link to="/stores" className="text-[13px] mt-2 inline-block">
              Open store directory
            </Link>
          )}
        </Card>
      </div>

      <Card
        title={t("home.pinned")}
        actions={
          canPortals && (
            <Link to="/portals" className="text-[13px]">
              {t("home.all_portals")}
            </Link>
          )
        }
      >
        {h.pinned_portals.length === 0 ? (
          <p className="muted m-0">{t("home.no_pinned")}</p>
        ) : (
          <div className="grid gap-3" style={{ gridTemplateColumns: "repeat(auto-fill, minmax(min(100%, 240px), 1fr))" }}>
            {h.pinned_portals.map((p) => (
              <PortalCard key={p.id} p={p} compact />
            ))}
          </div>
        )}
      </Card>

      {h.recent_portals.length > 0 && (
        <Card title={t("home.recent")}>
          <div className="grid gap-3" style={{ gridTemplateColumns: "repeat(auto-fill, minmax(min(100%, 240px), 1fr))" }}>
            {h.recent_portals.map((p) => (
              <PortalCard key={p.id} p={p} compact />
            ))}
          </div>
        </Card>
      )}

      <div className="grid gap-4 lg:grid-cols-2">
        {h.ct_summary && (
          <Card
            title={t("home.ct")}
            actions={
              <Link to="/control-tower" className="text-[13px]">
                {t("ct.title")}
              </Link>
            }
          >
            <div className="flex flex-wrap gap-3">
              {CT_ORDER.filter((s) => h.ct_summary!.counts[s]).map((s) => (
                <div key={s} className="flex items-center gap-2">
                  <StatusBadge value={s} />
                  <span className="font-semibold num">{fmtNum(h.ct_summary!.counts[s])}</span>
                </div>
              ))}
            </div>
            <div className="mt-3">
              <AsOf asOf={h.ct_summary.refreshed_at} />
            </div>
          </Card>
        )}

        {h.datasets.length > 0 && (
          <Card title={t("home.datasets")}>
            <ul className="list-none m-0 p-0">
              {h.datasets.map((d) => (
                <li key={d.code} className="flex flex-wrap items-center justify-between gap-2 py-2" style={{ borderBottom: "1px solid var(--border)" }}>
                  <span className="min-w-0">{d.name}</span>
                  <span className="flex items-center gap-2">
                    <AsOf asOf={d.as_of} freshness={null} />
                    <FreshnessBadge value={d.freshness} />
                  </span>
                </li>
              ))}
            </ul>
          </Card>
        )}
      </div>
    </div>
  );
}
