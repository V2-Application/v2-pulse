import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { ApiError } from "../api/client";
import { data as dataApi } from "../api/endpoints";
import { AsOf, Drawer, Empty, ErrorState, FreshnessBadge, PageHeader, Spinner, StatusBadge, TableWrap } from "../components/ui";
import { useI18n } from "../i18n";
import { fmtDateTime, fmtNum } from "../lib/format";
import { useCan } from "../lib/session";

function cadence(min?: number): string {
  if (!min) return "—";
  if (min % 1440 === 0) return `every ${min / 1440} d`;
  if (min % 60 === 0) return `every ${min / 60} h`;
  return `every ${min} min`;
}

export default function DataPage() {
  const { t } = useI18n();
  const can = useCan();
  const qc = useQueryClient();
  const q = useQuery({ queryKey: ["datasets"], queryFn: dataApi.datasets, refetchInterval: 60_000 });
  const [hist, setHist] = useState<string | null>(null);
  const [msg, setMsg] = useState<string | null>(null);

  const refresh = useMutation({
    mutationFn: (code: string) => dataApi.refresh(code),
    onSuccess: (_r, code) => {
      setMsg(`Refresh of ${code} queued. It will appear in History when it finishes.`);
      setTimeout(() => qc.invalidateQueries({ queryKey: ["datasets"] }), 4000);
    },
    onError: (e) => setMsg(e instanceof ApiError ? e.problem.detail || e.problem.title : String(e)),
  });

  const rows = q.data?.data ?? [];

  return (
    <div>
      <PageHeader title={t("data.title")} subtitle="Each dataset is checked against its freshness contract. A refresh that fails validation keeps the previous data." />
      {msg && (
        <div className="card p-3 mb-3" role="status">
          {msg}
        </div>
      )}
      {q.isLoading && <Spinner />}
      {q.isError && <ErrorState error={q.error} onRetry={() => q.refetch()} />}
      {q.isSuccess && rows.length === 0 && <Empty />}
      {rows.length > 0 && (
        <TableWrap>
          <table className="data">
            <thead>
              <tr>
                <th scope="col">Dataset</th>
                <th scope="col">Freshness</th>
                <th scope="col">As of</th>
                <th scope="col">Cadence</th>
                <th scope="col">Last refresh</th>
                <th scope="col" className="num">Rows</th>
                <th scope="col">
                  <span className="sr-only">Actions</span>
                </th>
              </tr>
            </thead>
            <tbody>
              {rows.map((d) => (
                <tr key={d.code}>
                  <td>
                    <div className="font-semibold">{d.name}</div>
                    <div className="text-xs muted break-all">
                      {d.code}
                      {d.source_object ? ` · ${d.source_object}` : ""}
                      {d.owner_dept ? ` · ${d.owner_dept}` : ""}
                    </div>
                  </td>
                  <td>
                    <FreshnessBadge value={d.freshness} />
                  </td>
                  <td className="text-xs whitespace-nowrap">{fmtDateTime(d.as_of)}</td>
                  <td className="text-xs whitespace-nowrap">{cadence(d.cadence_minutes)}</td>
                  <td className="text-xs">
                    {d.last_refresh ? (
                      <>
                        <StatusBadge value={d.last_refresh.verdict} /> {fmtDateTime(d.last_refresh.finished_at ?? d.last_refresh.started_at, false)}
                        {d.last_refresh.reason && <div className="muted mt-1">{d.last_refresh.reason}</div>}
                      </>
                    ) : (
                      "—"
                    )}
                  </td>
                  <td className="num">{fmtNum(d.last_refresh?.rows)}</td>
                  <td className="whitespace-nowrap">
                    <div className="flex gap-1">
                      <button className="btn btn-sm" onClick={() => setHist(d.code)}>
                        {t("data.history")}
                      </button>
                      {can("data.refresh") && (
                        <button className="btn btn-sm" onClick={() => refresh.mutate(d.code)} disabled={refresh.isPending && refresh.variables === d.code}>
                          {t("data.refresh")}
                        </button>
                      )}
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </TableWrap>
      )}
      <History code={hist} onClose={() => setHist(null)} />
    </div>
  );
}

function History({ code, onClose }: { code: string | null; onClose: () => void }) {
  const q = useQuery({ queryKey: ["refreshes", code], queryFn: () => dataApi.refreshes(code!), enabled: !!code });
  return (
    <Drawer open={!!code} onClose={onClose} title={`Refresh history · ${code ?? ""}`}>
      {q.isLoading && <Spinner />}
      {q.isError && <ErrorState error={q.error} />}
      {q.data && (
        <>
          <div className="mb-3">
            <AsOf meta={q.data.meta} />
          </div>
          {q.data.data.length === 0 ? (
            <Empty />
          ) : (
            <div className="overflow-x-auto">
              <table className="data">
                <thead>
                  <tr>
                    <th scope="col">Started</th>
                    <th scope="col">Verdict</th>
                    <th scope="col" className="num">Rows</th>
                    <th scope="col">Data as of</th>
                    <th scope="col">Reason</th>
                  </tr>
                </thead>
                <tbody>
                  {q.data.data.map((r, i) => (
                    <tr key={i}>
                      <td className="text-xs whitespace-nowrap">{fmtDateTime(r.started_at, false)}</td>
                      <td>
                        <StatusBadge value={r.verdict} />
                      </td>
                      <td className="num">{fmtNum(r.rows)}</td>
                      <td className="text-xs whitespace-nowrap">{fmtDateTime(r.as_of, false)}</td>
                      <td className="text-xs">{r.reason ?? ""}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </>
      )}
    </Drawer>
  );
}
