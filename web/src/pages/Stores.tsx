import { useInfiniteQuery } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { org } from "../api/endpoints";
import { AsOf, Empty, ErrorState, PageHeader, Spinner, TableWrap } from "../components/ui";
import { useI18n } from "../i18n";
import { fmtNum } from "../lib/format";

function useDebounced<T>(v: T, ms = 300): T {
  const [d, setD] = useState(v);
  useEffect(() => {
    const id = setTimeout(() => setD(v), ms);
    return () => clearTimeout(id);
  }, [v, ms]);
  return d;
}

export default function StoresPage() {
  const { t } = useI18n();
  const [f, setF] = useState({ q: "", zone: "", region: "", cluster: "" });
  const df = useDebounced(f);

  const q = useInfiniteQuery({
    queryKey: ["stores", df],
    queryFn: ({ pageParam }) => org.stores({ ...df, cursor: pageParam, limit: 100 }),
    initialPageParam: null as string | null,
    getNextPageParam: (last) => last.next_cursor ?? undefined,
  });

  const rows = q.data?.pages.flatMap((p) => p.data) ?? [];
  const meta = q.data?.pages[0]?.meta;
  const set = (k: keyof typeof f) => (e: React.ChangeEvent<HTMLInputElement>) => setF((s) => ({ ...s, [k]: e.target.value }));

  return (
    <div>
      <PageHeader title={t("stores.title")} subtitle={<AsOf meta={meta} />} />
      <div className="grid gap-2 mb-4" style={{ gridTemplateColumns: "repeat(auto-fit, minmax(min(100%, 160px), 1fr))" }}>
        <input className="input" type="search" placeholder="Store code or name" aria-label="Store code or name" value={f.q} onChange={set("q")} />
        <input className="input" placeholder="Zone (e.g. Z2)" aria-label="Zone" value={f.zone} onChange={set("zone")} />
        <input className="input" placeholder="Region code" aria-label="Region" value={f.region} onChange={set("region")} />
        <input className="input" placeholder="Cluster (e.g. R5-01)" aria-label="Cluster" value={f.cluster} onChange={set("cluster")} />
      </div>

      {q.isLoading && <Spinner />}
      {q.isError && <ErrorState error={q.error} onRetry={() => q.refetch()} />}
      {q.isSuccess && rows.length === 0 && <Empty>No stores in your scope match these filters.</Empty>}

      {rows.length > 0 && (
        <>
          <p className="text-xs muted mb-2">
            Showing {fmtNum(rows.length)} stores{q.hasNextPage ? " (more available)" : ""}. Only stores in your scope are listed.
          </p>
          <TableWrap>
            <table className="data">
              <thead>
                <tr>
                  <th scope="col">Store</th>
                  <th scope="col">Name</th>
                  <th scope="col">State</th>
                  <th scope="col">Zone</th>
                  <th scope="col">Region</th>
                  <th scope="col">Cluster</th>
                  <th scope="col">Cluster head</th>
                </tr>
              </thead>
              <tbody>
                {rows.map((s) => (
                  <tr key={s.store_code}>
                    <td className="font-semibold whitespace-nowrap">{s.store_code}</td>
                    <td>{s.store_name}</td>
                    <td>{s.state || "—"}</td>
                    <td className="whitespace-nowrap">{s.zone_code || "—"}</td>
                    <td>{s.region_code || "—"}</td>
                    <td className="whitespace-nowrap">{s.cluster_code || "—"}</td>
                    <td>
                      {s.cluster_head_name || "—"}
                      {s.cluster_head_ecode && <span className="muted text-xs"> · {s.cluster_head_ecode}</span>}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </TableWrap>
          {q.hasNextPage && (
            <button className="btn mt-3" onClick={() => q.fetchNextPage()} disabled={q.isFetchingNextPage}>
              {q.isFetchingNextPage ? t("common.loading") : t("common.load_more")}
            </button>
          )}
        </>
      )}
    </div>
  );
}
