import { useInfiniteQuery, useQuery } from "@tanstack/react-query";
import { useEffect, useMemo, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { logs, unwrap } from "../../api/endpoints";
import type { AccessLog, ActionLog, LogSummary } from "../../api/types";
import { httpTone, outcomeTone } from "../../components/Activity";
import { Icon } from "../../components/Icon";
import { Badge, Drawer, Empty, ErrorState, Spinner, TableWrap, Tabs } from "../../components/ui";
import { fmtDateTime, fmtNum } from "../../lib/format";

type Tab = "actions" | "access";

function todayIst(): string {
  // en-CA gives YYYY-MM-DD.
  return new Intl.DateTimeFormat("en-CA", { timeZone: "Asia/Kolkata" }).format(new Date());
}

export default function LogsAdmin() {
  const [sp, setSp] = useSearchParams();
  const tab = (sp.get("tab") as Tab) || "actions";
  const today = todayIst();
  const f = {
    actor: sp.get("actor") ?? "",
    text: sp.get("text") ?? "",
    from: sp.get("from") ?? (sp.get("request_id") ? "" : today),
    to: sp.get("to") ?? (sp.get("request_id") ? "" : today),
    outcome: sp.get("outcome") ?? "",
    kind: sp.get("kind") ?? "",
    status: sp.get("status") ?? "",
    request_id: sp.get("request_id") ?? "",
  };
  const [draft, setDraft] = useState(f);
  const [detail, setDetail] = useState<ActionLog | AccessLog | null>(null);
  // Keep the filter form in step when the URL changes (summary links, request drill-down).
  const spKey = sp.toString();
  useEffect(() => {
    setDraft(f);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [spKey]);

  const apply = (next: Partial<typeof f> & { tab?: Tab }) => {
    const merged = { ...f, tab, ...next };
    const p = new URLSearchParams();
    for (const [k, v] of Object.entries(merged)) if (v) p.set(k, String(v));
    setSp(p);
  };

  const actionParams = useMemo(
    () => ({ actor: f.actor, action: f.text, outcome: f.outcome, from: f.from, to: f.to, request_id: f.request_id }),
    [f.actor, f.text, f.outcome, f.from, f.to, f.request_id],
  );
  const accessParams = useMemo(
    () => ({ actor: f.actor, path: f.text, kind: f.kind, status: f.status, from: f.from, to: f.to, request_id: f.request_id }),
    [f.actor, f.text, f.kind, f.status, f.from, f.to, f.request_id],
  );

  const summary = useQuery({ queryKey: ["log-summary", f.from, f.to], queryFn: () => logs.summary({ from: f.from, to: f.to }) });
  const s = summary.data ? (unwrap<LogSummary>(summary.data).data as LogSummary) : null;

  const actions = useInfiniteQuery({
    queryKey: ["log-actions", actionParams],
    queryFn: ({ pageParam }) => logs.actions({ ...actionParams, cursor: pageParam, limit: 100 }),
    initialPageParam: null as string | null,
    getNextPageParam: (l) => l.next_cursor ?? undefined,
    enabled: tab === "actions",
  });
  const access = useInfiniteQuery({
    queryKey: ["log-access", accessParams],
    queryFn: ({ pageParam }) => logs.access({ ...accessParams, cursor: pageParam, limit: 100 }),
    initialPageParam: null as string | null,
    getNextPageParam: (l) => l.next_cursor ?? undefined,
    enabled: tab === "access",
  });
  const cur = tab === "actions" ? actions : access;
  const csv = logs.csvUrl(tab, tab === "actions" ? actionParams : accessParams);

  return (
    <div>
      {s && (
        <div className="grid gap-2 mb-4" style={{ gridTemplateColumns: "repeat(auto-fit, minmax(min(100%, 130px), 1fr))" }} aria-label="Summary">
          <Stat label="Actions" value={s.actions} />
          <Stat label="Denied" value={s.denied} tone={s.denied ? "warn" : undefined} />
          <Stat label="Failed" value={s.failed} tone={s.failed ? "bad" : undefined} />
          <Stat label="Page views" value={s.page_views} />
          <Stat label="API calls" value={s.api_calls} />
          <Stat label="Active users" value={s.active_users} />
        </div>
      )}
      {s && (s.top_paths.length > 0 || s.top_actors.length > 0) && (
        <div className="grid gap-3 md:grid-cols-2 mb-4 text-[13px]">
          <div className="card p-3">
            <div className="label">Top pages</div>
            <ol className="m-0 pl-5">
              {s.top_paths.slice(0, 5).map((p) => (
                <li key={p.path}>
                  <button className="text-left" style={{ background: "none", border: 0, color: "var(--brand)", cursor: "pointer", padding: 0 }} onClick={() => apply({ tab: "access", text: p.path, kind: "page" })}>
                    {p.path}
                  </button>{" "}
                  <span className="muted num">{fmtNum(p.n)}</span>
                </li>
              ))}
            </ol>
          </div>
          <div className="card p-3">
            <div className="label">Most active people</div>
            <ol className="m-0 pl-5">
              {s.top_actors.slice(0, 5).map((a) => (
                <li key={a.emp_code}>
                  <button className="text-left" style={{ background: "none", border: 0, color: "var(--brand)", cursor: "pointer", padding: 0 }} onClick={() => apply({ actor: a.emp_code })}>
                    {a.name} · {a.emp_code}
                  </button>{" "}
                  <span className="muted num">{fmtNum(a.n)}</span>
                </li>
              ))}
            </ol>
          </div>
        </div>
      )}

      <Tabs
        label="Log type"
        tabs={[
          { key: "actions", label: "Actions" },
          { key: "access", label: "Views & API calls" },
        ]}
        value={tab}
        onChange={(t) => apply({ tab: t })}
      />

      <form
        className="grid gap-2 mb-3 items-end"
        style={{ gridTemplateColumns: "repeat(auto-fit, minmax(min(100%, 150px), 1fr))" }}
        onSubmit={(e) => {
          e.preventDefault();
          apply(draft);
        }}
      >
        <div>
          <label className="label" htmlFor="lg-actor">
            Employee code
          </label>
          <input id="lg-actor" className="input" value={draft.actor} onChange={(e) => setDraft({ ...draft, actor: e.target.value.toUpperCase() })} />
        </div>
        <div>
          <label className="label" htmlFor="lg-text">
            {tab === "actions" ? "Action (prefix, e.g. admin.)" : "Path contains"}
          </label>
          <input id="lg-text" className="input" value={draft.text} onChange={(e) => setDraft({ ...draft, text: e.target.value })} />
        </div>
        <div>
          <label className="label" htmlFor="lg-from">
            From
          </label>
          <input id="lg-from" className="input" type="date" value={draft.from} onChange={(e) => setDraft({ ...draft, from: e.target.value })} />
        </div>
        <div>
          <label className="label" htmlFor="lg-to">
            To
          </label>
          <input id="lg-to" className="input" type="date" value={draft.to} onChange={(e) => setDraft({ ...draft, to: e.target.value })} />
        </div>
        {tab === "actions" ? (
          <div>
            <label className="label" htmlFor="lg-out">
              Outcome
            </label>
            <select id="lg-out" className="select" value={draft.outcome} onChange={(e) => setDraft({ ...draft, outcome: e.target.value })}>
              <option value="">Any</option>
              <option value="ok">ok</option>
              <option value="denied">denied</option>
              <option value="failed">failed</option>
            </select>
          </div>
        ) : (
          <>
            <div>
              <label className="label" htmlFor="lg-kind">
                Kind
              </label>
              <select id="lg-kind" className="select" value={draft.kind} onChange={(e) => setDraft({ ...draft, kind: e.target.value })}>
                <option value="">Any</option>
                <option value="page">Page view</option>
                <option value="api">API call</option>
              </select>
            </div>
            <div>
              <label className="label" htmlFor="lg-status">
                Status
              </label>
              <input id="lg-status" className="input" placeholder="e.g. 403" value={draft.status} onChange={(e) => setDraft({ ...draft, status: e.target.value })} />
            </div>
          </>
        )}
        <div className="flex gap-2">
          <button className="btn btn-primary" type="submit">
            Apply
          </button>
          <a className="btn no-underline" href={csv} download title="Export CSV (max 100,000 rows; the export is logged)">
            <Icon name="download" size={14} /> CSV
          </a>
        </div>
      </form>

      {f.request_id && (
        <p className="text-[13px] mb-2">
          Showing request <code>{f.request_id}</code>.{" "}
          <button style={{ background: "none", border: 0, color: "var(--brand)", cursor: "pointer", padding: 0 }} onClick={() => apply({ request_id: "", from: today, to: today })}>
            Clear
          </button>
        </p>
      )}

      {cur.isLoading && <Spinner />}
      {cur.isError && <ErrorState error={cur.error} onRetry={() => cur.refetch()} />}

      {tab === "actions" && actions.data && <ActionsTable rows={actions.data.pages.flatMap((p) => p.data)} onOpen={setDetail} />}
      {tab === "access" && access.data && <AccessTable rows={access.data.pages.flatMap((p) => p.data)} onOpen={setDetail} />}

      {cur.hasNextPage && (
        <button className="btn mt-3" onClick={() => cur.fetchNextPage()} disabled={cur.isFetchingNextPage}>
          {cur.isFetchingNextPage ? "Loading…" : "Load more"}
        </button>
      )}

      <Drawer open={!!detail} onClose={() => setDetail(null)} title="Log entry">
        {detail && (
          <>
            {detail.request_id && (
              <button
                className="btn btn-sm mb-3"
                onClick={() => {
                  const rid = detail.request_id!;
                  setDetail(null);
                  apply({ request_id: rid, from: "", to: "", actor: "", text: "", outcome: "", kind: "", status: "" });
                }}
              >
                Show all activity in this request
              </button>
            )}
            <pre className="text-xs p-3 rounded-md overflow-x-auto m-0" style={{ background: "var(--surface-2)", whiteSpace: "pre-wrap", wordBreak: "break-word" }}>
              {JSON.stringify(detail, null, 2)}
            </pre>
          </>
        )}
      </Drawer>
    </div>
  );
}

function Stat({ label, value, tone }: { label: string; value: number; tone?: "warn" | "bad" }) {
  return (
    <div className="card p-3">
      <div className="text-xs muted">{label}</div>
      <div className="text-xl font-semibold num" style={{ color: tone ? `var(--${tone})` : undefined }}>
        {fmtNum(value)}
      </div>
    </div>
  );
}

function ActionsTable({ rows, onOpen }: { rows: ActionLog[]; onOpen: (r: ActionLog) => void }) {
  if (!rows.length) return <Empty>No actions match.</Empty>;
  return (
    <TableWrap>
      <table className="data">
        <thead>
          <tr>
            <th scope="col">When</th>
            <th scope="col">Who</th>
            <th scope="col">Action</th>
            <th scope="col">Object</th>
            <th scope="col">Outcome</th>
            <th scope="col">IP</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.id} onClick={() => onOpen(r)} style={{ cursor: "pointer" }} tabIndex={0} onKeyDown={(e) => e.key === "Enter" && onOpen(r)}>
              <td className="text-xs whitespace-nowrap">{fmtDateTime(r.ts, false)}</td>
              <td className="text-[13px]">
                {r.actor_name || "—"}
                <div className="text-xs muted">{r.actor_emp_code}</div>
              </td>
              <td className="font-semibold text-[13px]">{r.action}</td>
              <td className="text-xs break-all">
                {r.object_type}
                {r.object_id ? ` · ${r.object_id}` : ""}
              </td>
              <td>
                <Badge tone={outcomeTone(r.outcome)}>{r.outcome}</Badge>
              </td>
              <td className="text-xs">{r.ip}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </TableWrap>
  );
}

function AccessTable({ rows, onOpen }: { rows: AccessLog[]; onOpen: (r: AccessLog) => void }) {
  if (!rows.length) return <Empty>No views or API calls match.</Empty>;
  return (
    <TableWrap>
      <table className="data">
        <thead>
          <tr>
            <th scope="col">When</th>
            <th scope="col">Who</th>
            <th scope="col">Kind</th>
            <th scope="col">Path</th>
            <th scope="col">Status</th>
            <th scope="col" className="num">ms</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.id} onClick={() => onOpen(r)} style={{ cursor: "pointer" }} tabIndex={0} onKeyDown={(e) => e.key === "Enter" && onOpen(r)}>
              <td className="text-xs whitespace-nowrap">{fmtDateTime(r.ts, false)}</td>
              <td className="text-[13px]">
                {r.actor_name || "—"}
                <div className="text-xs muted">{r.actor_emp_code}</div>
              </td>
              <td>
                <Badge tone={r.kind === "page" ? "info" : "muted"}>{r.kind === "page" ? "View" : "API"}</Badge>
              </td>
              <td className="text-xs break-all">
                {r.method && r.kind === "api" ? `${r.method} ` : ""}
                {r.path}
                {r.query ? `?${r.query}` : ""}
              </td>
              <td>{r.status ? <Badge tone={httpTone(r.status)}>{r.status}</Badge> : "—"}</td>
              <td className="num">{fmtNum(r.ms)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </TableWrap>
  );
}
