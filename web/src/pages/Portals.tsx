import { useQuery } from "@tanstack/react-query";
import { useMemo, useState } from "react";
import { portals as portalsApi } from "../api/endpoints";
import type { Portal } from "../api/types";
import { Icon } from "../components/Icon";
import { PortalCard } from "../components/PortalCard";
import { Empty, ErrorState, PageHeader, Spinner } from "../components/ui";
import { useI18n } from "../i18n";
import { fmtAgo } from "../lib/format";

export default function PortalsPage() {
  const { t } = useI18n();
  const q = useQuery({ queryKey: ["portals"], queryFn: portalsApi.list, refetchInterval: 120_000 });
  const [search, setSearch] = useState("");
  const [cat, setCat] = useState<string>("");

  const all = q.data?.data ?? [];
  const categories = useMemo(() => {
    const fromMeta = (q.data?.meta as { categories?: string[] } | undefined)?.categories;
    return fromMeta?.length ? fromMeta : Array.from(new Set(all.map((p) => p.category))).sort();
  }, [q.data, all]);

  const filtered = useMemo(() => {
    const s = search.trim().toLowerCase();
    return all
      .filter((p) => !cat || p.category === cat)
      .filter(
        (p) =>
          !s ||
          [p.name, p.description, p.category, p.owner_dept, p.owner_name, p.code, ...(p.tags ?? [])]
            .filter(Boolean)
            .some((x) => String(x).toLowerCase().includes(s)),
      );
  }, [all, search, cat]);

  const pinned = filtered.filter((p) => p.pinned);
  const rest = filtered.filter((p) => !p.pinned);
  const byCat = useMemo(() => {
    const m = new Map<string, Portal[]>();
    for (const p of rest) m.set(p.category, [...(m.get(p.category) ?? []), p]);
    return Array.from(m.entries()).sort((a, b) => categories.indexOf(a[0]) - categories.indexOf(b[0]));
  }, [rest, categories]);

  const down = all.filter((p) => p.status === "down").length;
  const lastCheck = all.map((p) => p.status_checked_at).filter(Boolean).sort().pop();

  return (
    <div>
      <PageHeader
        title={t("portals.title")}
        subtitle={
          <span>
            {t("portals.subtitle")}{" "}
            {all.length > 0 && (
              <span className="text-xs">
                {all.length} portals
                {down > 0 && <span style={{ color: "var(--bad)" }}> · {down} down</span>}
                {lastCheck && ` · checked ${fmtAgo(lastCheck)}`}
              </span>
            )}
          </span>
        }
      />

      <div className="flex flex-col gap-3 mb-5">
        <div className="relative max-w-xl">
          <span className="absolute left-3 top-1/2 -translate-y-1/2 muted" aria-hidden="true">
            <Icon name="search" />
          </span>
          <input
            className="input"
            style={{ paddingLeft: 36 }}
            type="search"
            placeholder={t("portals.search")}
            aria-label={t("portals.search")}
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
        </div>
        <div className="flex flex-wrap gap-2" role="group" aria-label="Category">
          <button className="chip" aria-pressed={cat === ""} onClick={() => setCat("")}>
            {t("common.all")}
          </button>
          {categories.map((c) => (
            <button key={c} className="chip" aria-pressed={cat === c} onClick={() => setCat(cat === c ? "" : c)}>
              {c}
            </button>
          ))}
        </div>
      </div>

      {q.isLoading && <Spinner />}
      {q.isError && <ErrorState error={q.error} onRetry={() => q.refetch()} />}
      {q.isSuccess && filtered.length === 0 && <Empty>{t("portals.none")}</Empty>}

      {pinned.length > 0 && (
        <section className="mb-6" aria-labelledby="pinned-h">
          <h2 id="pinned-h" className="text-sm font-semibold muted uppercase tracking-wide mb-2">
            {t("portals.pinned")}
          </h2>
          <Grid items={pinned} />
        </section>
      )}

      {byCat.map(([c, items]) => (
        <section key={c} className="mb-6" aria-labelledby={`cat-${c}`}>
          <h2 id={`cat-${c}`} className="text-sm font-semibold muted uppercase tracking-wide mb-2">
            {c} <span className="font-normal">({items.length})</span>
          </h2>
          <Grid items={items} />
        </section>
      ))}
    </div>
  );
}

function Grid({ items }: { items: Portal[] }) {
  return (
    <div className="grid gap-3" style={{ gridTemplateColumns: "repeat(auto-fill, minmax(min(100%, 280px), 1fr))" }}>
      {items.map((p) => (
        <PortalCard key={p.id} p={p} />
      ))}
    </div>
  );
}
