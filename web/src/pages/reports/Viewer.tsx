import { useInfiniteQuery, useQuery } from "@tanstack/react-query";
import { useMemo, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { ct, library, unwrap } from "../../api/endpoints";
import type { CtReport, Report } from "../../api/types";
import { Icon } from "../../components/Icon";
import { AsOf, Card, Empty, ErrorState, PageHeader, Spinner, StatusBadge, TableWrap } from "../../components/ui";
import { fmtDateTime, fmtNum } from "../../lib/format";
import { treeLabel } from "./treeUtil";

export default function ReportViewer() {
  const { code = "" } = useParams();
  const q = useQuery({ queryKey: ["lib-report", code], queryFn: () => library.report(code) });
  if (q.isLoading) return <Spinner />;
  if (q.isError || !q.data) return <ErrorState error={q.error} onRetry={() => q.refetch()} />;
  const r = unwrap<Report>(q.data).data as Report;

  return (
    <div>
      <nav aria-label="Breadcrumb" className="text-[13px] mb-2 flex flex-wrap gap-1 items-center">
        <Link to="/reports">Report library</Link>
        {r.placements?.[0] && (
          <>
            <Icon name="chevron" size={12} />
            <Link to={`/reports?tree=${encodeURIComponent(r.placements[0].tree)}&folder=${r.placements[0].folder_id}`}>
              {treeLabel(r.placements[0].tree)} › {r.placements[0].path_names.join(" › ")}
            </Link>
          </>
        )}
      </nav>
      <PageHeader
        title={r.name}
        subtitle={
          <span className="flex flex-wrap items-center gap-2">
            <span>{r.code}</span>
            <span>· {r.layer === "central" ? "Central" : "Department"}</span>
            {r.owner_dept && <span>· {r.owner_dept}</span>}
            {r.status !== "live" && <StatusBadge value={r.status === "deprecated" ? "RETIRED" : "SCHEDULED"} />}
          </span>
        }
      />
      {r.description && <p className="mt-0 mb-4" style={{ color: "var(--text-2)" }}>{r.description}</p>}
      {r.kind === "table" && <TableReport r={r} />}
      {(r.kind === "link" || r.kind === "portal") && <LinkReport r={r} />}
      {r.kind === "file" && <FileReport r={r} />}
      {r.kind === "control_tower" && <CtReportView r={r} />}
      {r.placements && r.placements.length > 1 && (
        <p className="text-xs muted mt-4">
          Also filed in:{" "}
          {r.placements.slice(1).map((p, i) => (
            <span key={i}>
              {i > 0 && "; "}
              <Link to={`/reports?tree=${encodeURIComponent(p.tree)}&folder=${p.folder_id}`}>
                {treeLabel(p.tree)} › {p.path_names.join(" › ")}
              </Link>
            </span>
          ))}
        </p>
      )}
    </div>
  );
}

function TableReport({ r }: { r: Report }) {
  const declared = r.params ?? [];
  const initial = Object.fromEntries(declared.map((p) => [p.name, p.default ?? ""]));
  const [draft, setDraft] = useState<Record<string, string>>(initial);
  const [applied, setApplied] = useState<Record<string, string>>(initial);
  const [sort, setSort] = useState<{ col: string; dir: "asc" | "desc" } | null>(null);

  const query = useMemo(() => ({ ...applied, sort: sort?.col, dir: sort?.dir }), [applied, sort]);
  const q = useInfiniteQuery({
    queryKey: ["lib-data", r.code, query],
    queryFn: ({ pageParam }) => library.data(r.code, { ...query, cursor: pageParam, limit: 200 }),
    initialPageParam: null as string | null,
    getNextPageParam: (last) => last.next_cursor ?? undefined,
  });
  const rows = q.data?.pages.flatMap((p) => p.data) ?? [];
  const meta = q.data?.pages[0]?.meta as (Record<string, unknown> & { columns?: { name: string; type?: string }[]; row_count?: number }) | undefined;
  // 29-Dec-2026: Loss & Prevention (AUDIT) reports show their headers in upper case
  const upper = r.owner_dept === "AUDIT";
  const cols = meta?.columns?.length ? meta.columns : rows[0] ? Object.keys(rows[0]).map((name) => ({ name, type: typeof rows[0][name] === "number" ? "number" : "text" })) : [];

  const clickSort = (c: string) => setSort((s) => (s?.col === c ? (s.dir === "asc" ? { col: c, dir: "desc" } : null) : { col: c, dir: "asc" }));

  return (
    <div>
      {declared.length > 0 && (
        <form
          className="card p-3 mb-3 grid gap-2 items-end"
          style={{ gridTemplateColumns: "repeat(auto-fit, minmax(min(100%, 180px), 1fr))" }}
          onSubmit={(e) => {
            e.preventDefault();
            setApplied(draft);
          }}
        >
          {declared.map((p) => (
            <div key={p.name}>
              <label className="label" htmlFor={`p-${p.name}`}>
                {p.label ?? p.name}
                {p.required ? " *" : ""}
              </label>
              {p.type === "select" && p.options ? (
                <select id={`p-${p.name}`} className="select" value={draft[p.name] ?? ""} onChange={(e) => setDraft({ ...draft, [p.name]: e.target.value })}>
                  <option value="">All</option>
                  {p.options.map((o) => (
                    <option key={o}>{o}</option>
                  ))}
                </select>
              ) : (
                <input
                  id={`p-${p.name}`}
                  className="input"
                  type={p.type === "date" ? "date" : p.type === "number" ? "number" : "text"}
                  value={draft[p.name] ?? ""}
                  onChange={(e) => setDraft({ ...draft, [p.name]: e.target.value })}
                />
              )}
            </div>
          ))}
          <button className="btn btn-primary" type="submit">
            Apply
          </button>
        </form>
      )}

      <div className="flex flex-wrap items-center justify-between gap-2 mb-2">
        <span className="flex flex-wrap items-center gap-3 text-[13px]">
          <AsOf meta={meta} />
          {meta?.row_count != null && <span className="muted num">{fmtNum(meta.row_count)} rows</span>}
        </span>
        <a className="btn btn-sm no-underline" href={library.csvUrl(r.code, query)} download>
          <Icon name="download" size={14} /> Download CSV
        </a>
      </div>

      {q.isLoading && <Spinner />}
      {q.isError && <ErrorState error={q.error} onRetry={() => q.refetch()} />}
      {q.isSuccess && rows.length === 0 && <Empty>No rows for these filters.</Empty>}
      {rows.length > 0 && (
        <TableWrap>
          <table className="data">
            <thead>
              <tr>
                {cols.map((c) => (
                  <th key={c.name} scope="col" className={c.type === "number" ? "num" : undefined} aria-sort={sort?.col === c.name ? (sort.dir === "asc" ? "ascending" : "descending") : "none"}>
                    <button style={{ background: "none", border: 0, cursor: "pointer", color: "inherit", font: "inherit", padding: 0 }} onClick={() => clickSort(c.name)}>
                      {upper ? c.name.replace(/_/g, " ").toUpperCase() : c.name}
                      {sort?.col === c.name ? (sort.dir === "asc" ? " ▲" : " ▼") : ""}
                    </button>
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {rows.map((row, i) => (
                <tr key={i}>
                  {cols.map((c) => {
                    const v = row[c.name];
                    return (
                      <td key={c.name} className={typeof v === "number" ? "num" : undefined}>
                        {typeof v === "number" ? fmtNum(v, Number.isInteger(v) ? 0 : 2) : v == null ? "—" : String(v)}
                      </td>
                    );
                  })}
                </tr>
              ))}
            </tbody>
          </table>
        </TableWrap>
      )}
      {q.hasNextPage && (
        <button className="btn mt-3" onClick={() => q.fetchNextPage()} disabled={q.isFetchingNextPage}>
          {q.isFetchingNextPage ? "Loading…" : "Load more"}
        </button>
      )}
    </div>
  );
}

async function openReport(code: string, fallback?: string | null) {
  const w = window.open("about:blank", "_blank");
  let url = fallback ?? "";
  try {
    const res = await library.open(code);
    if (res?.url) url = res.url;
  } catch {
    /* logging failed; still open */
  }
  if (!url) {
    w?.close();
    return;
  }
  if (w) {
    try {
      w.opener = null;
    } catch {
      /* ignore */
    }
    w.location.href = url;
  } else window.open(url, "_blank", "noopener");
}

function LinkReport({ r }: { r: Report }) {
  return (
    <Card>
      <div className="flex flex-wrap items-center gap-3">
        <Icon name={r.kind === "portal" ? "grid" : "link"} size={22} />
        <div className="min-w-0 flex-1">
          <div className="font-semibold">{r.kind === "portal" ? `Opens in portal: ${r.portal_code}` : "External report"}</div>
          {r.url && <div className="text-xs muted break-all">{r.url}</div>}
        </div>
        <button className="btn btn-primary" onClick={() => openReport(r.code, r.url)}>
          Open <Icon name="external" size={14} />
        </button>
      </div>
    </Card>
  );
}

function FileReport({ r }: { r: Report }) {
  return (
    <Card>
      <div className="flex flex-wrap items-center gap-3">
        <Icon name="file" size={22} />
        <div className="min-w-0 flex-1">
          <div className="font-semibold">File</div>
          {r.file_path && <div className="text-xs muted break-all">{r.file_path.split(/[\\/]/).pop()}</div>}
        </div>
        <a className="btn btn-primary no-underline" href={library.fileUrl(r.code)} download>
          <Icon name="download" size={14} /> Download
        </a>
      </div>
    </Card>
  );
}

function CtReportView({ r }: { r: Report }) {
  const q = useQuery({ queryKey: ["ct-report", r.ct_report_id], queryFn: () => ct.report(r.ct_report_id!), enabled: !r.ct_status && !!r.ct_report_id });
  const s: CtReport | null = r.ct_status ?? (q.data ? (unwrap<CtReport>(q.data).data as CtReport) : null);
  if (!s && q.isLoading) return <Spinner />;
  if (!s && q.isError) return <ErrorState error={q.error} />;
  if (!s) return <Empty>No live status is linked to this report.</Empty>;
  return (
    <Card title="Live status" actions={<StatusBadge value={s.status} />}>
      {s.reasons.length > 0 && (
        <ul className="m-0 pl-5 text-[13px] mb-3">
          {s.reasons.map((x, i) => (
            <li key={i}>{x}</li>
          ))}
        </ul>
      )}
      <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-1 text-[13px] m-0">
        <dt className="muted">Data as of</dt>
        <dd className="m-0">
          {fmtDateTime(s.freshness?.ts)} {s.freshness?.age_hours != null && <span className="muted">({s.freshness.age_hours} h old)</span>}
        </dd>
        <dt className="muted">Last run</dt>
        <dd className="m-0">
          {s.last_run ? (
            <>
              <StatusBadge value={s.last_run.state} /> {fmtDateTime(s.last_run.completed)}
            </>
          ) : (
            "—"
          )}
        </dd>
        <dt className="muted">Next run</dt>
        <dd className="m-0">{fmtDateTime(s.next_run)}</dd>
      </dl>
      <div className="flex flex-wrap gap-2 mt-3">
        <Link className="btn btn-sm no-underline" to="/control-tower">
          <Icon name="tower" size={14} /> Control Tower
        </Link>
        {r.url && (
          <button className="btn btn-sm btn-primary" onClick={() => openReport(r.code, r.url)}>
            Open report <Icon name="external" size={14} />
          </button>
        )}
      </div>
    </Card>
  );
}
