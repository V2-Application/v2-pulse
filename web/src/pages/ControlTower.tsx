import { useQuery } from "@tanstack/react-query";
import { useMemo, useState } from "react";
import { ct, unwrap } from "../api/endpoints";
import type { CtReport } from "../api/types";
import { AsOf, Card, Drawer, Empty, ErrorState, PageHeader, Spinner, StatusBadge, TableWrap, Tabs } from "../components/ui";
import { useI18n } from "../i18n";
import { fmtDateTime, fmtDuration, fmtNum } from "../lib/format";
import { useCan } from "../lib/session";

type Tab = "reports" | "loads" | "dfs";
const STATUSES = ["FAILED", "STALE", "WARN", "SUSPENDED", "RUNNING", "OK", "UNMONITORED"];

export default function ControlTowerPage() {
  const { t } = useI18n();
  const can = useCan();
  const all = can("ct.view_all");
  const tabs: { key: Tab; label: string }[] = [
    { key: "reports", label: t("ct.reports") },
    ...(all ? [{ key: "loads" as Tab, label: t("ct.loads") }, { key: "dfs" as Tab, label: t("ct.dfs") }] : []),
  ];
  const [tab, setTab] = useState<Tab>("reports");
  const summary = useQuery({ queryKey: ["ct-summary"], queryFn: ct.summary, refetchInterval: 120_000 });
  const s = summary.data?.data;

  return (
    <div>
      <PageHeader title={t("ct.title")} subtitle={<AsOf meta={summary.data?.meta} asOf={summary.data?.meta?.as_of ?? s?.refreshed_at} />} />
      {s?.error && (
        <div className="card p-3 mb-4" role="alert" style={{ background: "var(--warn-soft)" }}>
          Last snapshot refresh failed: {s.error}. Showing the previous snapshot.
        </div>
      )}
      {s && (
        <div className="flex flex-wrap gap-2 mb-4" aria-label="Report status counts">
          {STATUSES.filter((x) => s.counts_by_status?.[x]).map((x) => (
            <span key={x} className="card px-3 py-2 flex items-center gap-2">
              <StatusBadge value={x} />
              <span className="font-semibold num">{fmtNum(s.counts_by_status[x])}</span>
            </span>
          ))}
        </div>
      )}
      <Tabs tabs={tabs} value={tab} onChange={setTab} label={t("ct.title")} />
      {tab === "reports" && <Reports departments={s?.by_department ?? []} />}
      {tab === "loads" && all && <LoadsTab />}
      {tab === "dfs" && all && <DfsTab />}
    </div>
  );
}

function Reports({ departments }: { departments: { code: string; name: string }[] }) {
  const [dept, setDept] = useState("");
  const [status, setStatus] = useState("");
  const [search, setSearch] = useState("");
  const [open, setOpen] = useState<string | null>(null);
  const q = useQuery({ queryKey: ["ct-reports", dept, status], queryFn: () => ct.reports({ department: dept, status }) });
  const rows = useMemo(() => {
    const s = search.trim().toLowerCase();
    return (q.data?.data ?? []).filter((r) => !s || r.name.toLowerCase().includes(s) || r.id.toLowerCase().includes(s));
  }, [q.data, search]);

  return (
    <div>
      <div className="grid gap-2 mb-3" style={{ gridTemplateColumns: "repeat(auto-fit, minmax(min(100%, 180px), 1fr))" }}>
        <input className="input" type="search" placeholder="Search reports" aria-label="Search reports" value={search} onChange={(e) => setSearch(e.target.value)} />
        <select className="select" aria-label="Department" value={dept} onChange={(e) => setDept(e.target.value)}>
          <option value="">All departments</option>
          {departments.map((d) => (
            <option key={d.code} value={d.code}>
              {d.name}
            </option>
          ))}
        </select>
        <select className="select" aria-label="Status" value={status} onChange={(e) => setStatus(e.target.value)}>
          <option value="">All statuses</option>
          {STATUSES.map((x) => (
            <option key={x} value={x}>
              {x}
            </option>
          ))}
        </select>
      </div>
      {q.isLoading && <Spinner />}
      {q.isError && <ErrorState error={q.error} onRetry={() => q.refetch()} />}
      {q.isSuccess && rows.length === 0 && <Empty />}
      {rows.length > 0 && (
        <TableWrap>
          <table className="data">
            <thead>
              <tr>
                <th scope="col">Status</th>
                <th scope="col">Report</th>
                <th scope="col">Dept</th>
                <th scope="col">Why</th>
                <th scope="col" className="num">Data age</th>
                <th scope="col">Last run</th>
                <th scope="col">Next run</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((r) => (
                <tr key={r.id} onClick={() => setOpen(r.id)} style={{ cursor: "pointer" }}>
                  <td>
                    <StatusBadge value={r.status} />
                  </td>
                  <td>
                    <button className="text-left font-semibold" style={{ background: "none", border: 0, color: "var(--brand)", cursor: "pointer", padding: 0 }} onClick={() => setOpen(r.id)}>
                      {r.name}
                    </button>
                    {r.owner && <div className="text-xs muted">{r.owner}</div>}
                  </td>
                  <td className="whitespace-nowrap">{r.department}</td>
                  <td className="text-[13px]" style={{ maxWidth: 420 }}>
                    {r.reasons.slice(0, 2).join("; ") || "—"}
                  </td>
                  <td className="num whitespace-nowrap">
                    {r.freshness?.age_hours != null ? `${r.freshness.age_hours} h` : "—"}
                    {r.max_age_hours != null && <span className="muted text-xs"> / {r.max_age_hours} h</span>}
                  </td>
                  <td className="whitespace-nowrap">
                    {r.last_run ? (
                      <>
                        <StatusBadge value={r.last_run.state} /> <span className="text-xs muted">{fmtDateTime(r.last_run.completed, false)}</span>
                      </>
                    ) : (
                      "—"
                    )}
                  </td>
                  <td className="whitespace-nowrap text-xs">{fmtDateTime(r.next_run, false)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </TableWrap>
      )}
      <ReportDrawer id={open} onClose={() => setOpen(null)} />
    </div>
  );
}

function ReportDrawer({ id, onClose }: { id: string | null; onClose: () => void }) {
  const q = useQuery({ queryKey: ["ct-report", id], queryFn: () => ct.report(id!), enabled: !!id });
  const r = q.data ? (unwrap<CtReport>(q.data).data as CtReport) : null;
  return (
    <Drawer open={!!id} onClose={onClose} title={r?.name ?? "Report"}>
      {q.isLoading && <Spinner />}
      {q.isError && <ErrorState error={q.error} />}
      {r && (
        <div className="flex flex-col gap-4">
          <div className="flex flex-wrap items-center gap-2">
            <StatusBadge value={r.status} />
            <span className="muted">{r.department}</span>
            {r.runner && <span className="muted">· runner {r.runner}</span>}
          </div>
          {r.reasons.length > 0 && (
            <ul className="m-0 pl-5 text-[13px]">
              {r.reasons.map((x, i) => (
                <li key={i}>{x}</li>
              ))}
            </ul>
          )}
          <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-1 text-[13px] m-0">
            <dt className="muted">Freshness source</dt>
            <dd className="m-0 break-words">{r.freshness?.source ?? "—"}</dd>
            <dt className="muted">Data as of</dt>
            <dd className="m-0">{fmtDateTime(r.freshness?.ts)}</dd>
            <dt className="muted">Limit</dt>
            <dd className="m-0">{r.max_age_hours != null ? `${r.max_age_hours} h` : "—"}</dd>
            <dt className="muted">Schedule</dt>
            <dd className="m-0">{r.schedule_note || "—"}</dd>
            {r.freshness?.error && (
              <>
                <dt className="muted">Check error</dt>
                <dd className="m-0" style={{ color: "var(--bad)" }}>
                  {r.freshness.error}
                </dd>
              </>
            )}
          </dl>
          {(r.task_details ?? []).map((tk) => (
            <Card key={tk.fqn} title={<span className="break-all">{tk.name}</span>} actions={<StatusBadge value={tk.health} />}>
              <div className="text-xs muted mb-2 break-all">
                {tk.fqn} · {tk.state} {tk.schedule_text ? `· ${tk.schedule_text}` : ""}
              </div>
              <div className="overflow-x-auto">
                <table className="data">
                  <thead>
                    <tr>
                      <th scope="col">State</th>
                      <th scope="col">Started</th>
                      <th scope="col" className="num">Duration</th>
                      <th scope="col">Error</th>
                    </tr>
                  </thead>
                  <tbody>
                    {tk.runs.slice(0, 20).map((run, i) => (
                      <tr key={i}>
                        <td>
                          <StatusBadge value={run.state} />
                        </td>
                        <td className="whitespace-nowrap text-xs">{fmtDateTime(run.started ?? run.scheduled, false)}</td>
                        <td className="num">{fmtDuration(run.duration_s)}</td>
                        <td className="text-xs" style={{ color: run.error ? "var(--bad)" : undefined }}>
                          {run.error ?? ""}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </Card>
          ))}
          {r.tasks.length === 0 && <p className="muted m-0">No Snowflake task is linked to this report.</p>}
        </div>
      )}
    </Drawer>
  );
}

function LoadsTab() {
  const q = useQuery({ queryKey: ["ct-loads"], queryFn: ct.loads, refetchInterval: 120_000 });
  const [lane, setLane] = useState("");
  const [hideOk, setHideOk] = useState(false);
  if (q.isLoading) return <Spinner />;
  if (q.isError) return <ErrorState error={q.error} onRetry={() => q.refetch()} />;
  const { data, meta } = unwrap(q.data!);
  const d = data as { lanes: import("../api/types").Lane[]; tables: import("../api/types").LoadTable[] };
  const tables = d.tables.filter((x) => (!lane || x.lane === lane) && (!hideOk || !["OK", "RUNNING", "RETIRED"].includes(x.status)));
  return (
    <div>
      <div className="mb-3">
        <AsOf meta={meta} />
      </div>
      <div className="grid gap-3 mb-4" style={{ gridTemplateColumns: "repeat(auto-fill, minmax(min(100%, 240px), 1fr))" }}>
        {d.lanes.map((l) => (
          <button
            key={l.lane}
            className="card p-3 text-left"
            style={{ cursor: "pointer", outline: lane === l.lane ? "2px solid var(--brand)" : undefined }}
            aria-pressed={lane === l.lane}
            onClick={() => setLane(lane === l.lane ? "" : l.lane)}
          >
            <div className="font-semibold">{l.name}</div>
            <div className="text-[13px] mt-1 num">
              {l.on_schedule}/{l.tables} on schedule · {l.loaded_24h} loaded in 24 h
            </div>
            <div className="flex flex-wrap gap-1 mt-2">
              {Object.entries(l.counts)
                .filter(([k]) => k !== "OK")
                .map(([k, n]) => (
                  <span key={k} className="flex items-center gap-1">
                    <StatusBadge value={k} /> <span className="text-xs num">{n}</span>
                  </span>
                ))}
            </div>
            <div className="text-xs muted mt-2">Last load {fmtDateTime(l.last_load, false)}</div>
          </button>
        ))}
      </div>
      <label className="inline-flex items-center gap-2 mb-2 text-[13px]">
        <input type="checkbox" checked={hideOk} onChange={(e) => setHideOk(e.target.checked)} /> Only problems
      </label>
      <TableWrap>
        <table className="data">
          <thead>
            <tr>
              <th scope="col">Status</th>
              <th scope="col">Table</th>
              <th scope="col">Lane</th>
              <th scope="col">Why</th>
              <th scope="col">Last good load</th>
              <th scope="col" className="num">Rows 24 h</th>
              <th scope="col" className="num">7-day success</th>
            </tr>
          </thead>
          <tbody>
            {tables.map((x) => (
              <tr key={x.lane + x.table}>
                <td>
                  <StatusBadge value={x.status} />
                </td>
                <td className="font-semibold">{x.table}</td>
                <td className="text-xs">{x.lane_name}</td>
                <td className="text-[13px]">{x.reason}</td>
                <td className="text-xs whitespace-nowrap">{fmtDateTime(x.last_ok, false)}</td>
                <td className="num">{fmtNum(x.rows_24h)}</td>
                <td className="num">{x.success_rate_7d != null ? `${x.success_rate_7d}%` : "—"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </TableWrap>
    </div>
  );
}

function DfsTab() {
  const q = useQuery({ queryKey: ["ct-dfs"], queryFn: ct.dfs });
  if (q.isLoading) return <Spinner />;
  if (q.isError) return <ErrorState error={q.error} onRetry={() => q.refetch()} />;
  const { data, meta } = unwrap(q.data!);
  const d = data as import("../api/types").Dfs;
  return (
    <div className="flex flex-col gap-4">
      <AsOf meta={meta} />
      {d.error && (
        <div className="card p-3" role="alert" style={{ background: "var(--warn-soft)" }}>
          {d.error}
        </div>
      )}
      <Card title={`DFS reports (${d.reports.length})`}>
        <GenericTable rows={d.reports} />
      </Card>
      <Card title={`DFS jobs (${d.jobs.length})`}>
        <GenericTable rows={d.jobs} />
      </Card>
    </div>
  );
}

/** DFS rows come straight from the legacy collector; show their scalar fields as columns. */
function GenericTable({ rows }: { rows: Record<string, unknown>[] }) {
  if (!rows.length) return <Empty />;
  const cols = Object.keys(rows[0]).filter((k) => rows.some((r) => r[k] !== null && typeof r[k] !== "object")).slice(0, 8);
  return (
    <div className="overflow-x-auto">
      <table className="data">
        <thead>
          <tr>
            {cols.map((c) => (
              <th key={c} scope="col">
                {c.replace(/_/g, " ")}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.slice(0, 300).map((r, i) => (
            <tr key={i}>
              {cols.map((c) => {
                const v = r[c];
                const isStatus = c.toLowerCase().includes("status");
                return (
                  <td key={c} className="text-[13px]">
                    {isStatus && typeof v === "string" ? <StatusBadge value={v.toUpperCase()} /> : typeof v === "string" && /^\d{4}-\d\d-\d\dT/.test(v) ? fmtDateTime(v, false) : String(v ?? "—")}
                  </td>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
