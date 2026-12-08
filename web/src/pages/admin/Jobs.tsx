import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { admin, unwrap } from "../../api/endpoints";
import type { Job } from "../../api/types";
import { Badge, Drawer, Empty, ErrorState, errText, Spinner, StatusBadge, TableWrap } from "../../components/ui";
import { fmtAgo, fmtDateTime, fmtDuration, fmtNum, toDate } from "../../lib/format";
import { useCan } from "../../lib/session";

export default function JobsAdmin() {
  const can = useCan();
  const qc = useQueryClient();
  const q = useQuery({ queryKey: ["admin-jobs"], queryFn: admin.jobs, refetchInterval: 30_000 });
  const [msg, setMsg] = useState<string | null>(null);
  const [hist, setHist] = useState<Job | null>(null);
  const run = useMutation({
    mutationFn: (code: string) => admin.runJob(code),
    onSuccess: (_r, code) => {
      setMsg(`${code} queued.`);
      setTimeout(() => qc.invalidateQueries({ queryKey: ["admin-jobs"] }), 3000);
    },
    onError: (e) => setMsg(errText(e)),
  });
  if (q.isLoading) return <Spinner />;
  if (q.isError) return <ErrorState error={q.error} onRetry={() => q.refetch()} />;
  const jobs = unwrap<Job[]>(q.data!).data as Job[];
  return (
    <div>
      {msg && (
        <div className="card p-3 mb-3" role="status">
          {msg}
        </div>
      )}
      <TableWrap>
        <table className="data">
          <thead>
            <tr>
              <th scope="col">Job</th>
              <th scope="col">Schedule</th>
              <th scope="col">Last run</th>
              <th scope="col">Next run</th>
              <th scope="col">
                <span className="sr-only">Actions</span>
              </th>
            </tr>
          </thead>
          <tbody>
            {jobs.map((j) => (
              <tr key={j.code}>
                <td>
                  <div className="font-semibold">{j.name}</div>
                  <div className="text-xs muted">
                    {j.code} {!j.enabled && <Badge tone="muted">disabled</Badge>}
                  </div>
                </td>
                <td className="text-xs">{j.schedule || "—"}</td>
                <td className="text-xs">
                  {j.last_run ? (
                    <>
                      <StatusBadge value={j.last_run.status} /> {fmtAgo(j.last_run.finished_at ?? j.last_run.started_at)}
                      {j.last_run.message && <div className="muted mt-1">{j.last_run.message}</div>}
                    </>
                  ) : (
                    "Never"
                  )}
                </td>
                <td className="text-xs whitespace-nowrap">{fmtDateTime(j.next_run_at, false)}</td>
                <td>
                  {can("admin.jobs.run") || can("admin.jobs.view") ? (
                    <button className="btn btn-sm" onClick={() => run.mutate(j.code)} disabled={run.isPending && run.variables === j.code}>
                      Run now
                    </button>
                  ) : null}{" "}
                  <button className="btn btn-sm" onClick={() => setHist(j)}>
                    History
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </TableWrap>
      <Drawer open={!!hist} onClose={() => setHist(null)} title={`Runs · ${hist?.name ?? ""}`}>
        {hist && <Runs code={hist.code} />}
      </Drawer>
    </div>
  );
}

function Runs({ code }: { code: string }) {
  const q = useQuery({ queryKey: ["job-runs", code], queryFn: () => admin.jobRuns(code) });
  if (q.isLoading) return <Spinner />;
  if (q.isError) return <ErrorState error={q.error} />;
  const runs = q.data?.data ?? [];
  if (!runs.length) return <Empty>No runs yet.</Empty>;
  return (
    <div className="overflow-x-auto">
      <table className="data">
        <thead>
          <tr>
            <th scope="col">Started</th>
            <th scope="col">Status</th>
            <th scope="col" className="num">Duration</th>
            <th scope="col" className="num">Rows</th>
            <th scope="col">Message</th>
          </tr>
        </thead>
        <tbody>
          {runs.map((r, i) => {
            const s = toDate(r.started_at ?? null);
            const f = toDate(r.finished_at ?? null);
            return (
              <tr key={r.id ?? i}>
                <td className="text-xs whitespace-nowrap">
                  {fmtDateTime(r.started_at, false)}
                  {r.triggered_by ? <div className="muted">{r.triggered_by}</div> : null}
                </td>
                <td>
                  <StatusBadge value={r.status} />
                </td>
                <td className="num">{s && f ? fmtDuration((f.getTime() - s.getTime()) / 1000) : "—"}</td>
                <td className="num">{fmtNum(r.rows ?? null)}</td>
                <td className="text-xs">{r.message ?? ""}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
