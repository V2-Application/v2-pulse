import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { portals as portalsApi } from "../api/endpoints";
import type { Portal } from "../api/types";
import { useI18n } from "../i18n";
import { fmtAgo } from "../lib/format";
import { openPortal } from "../lib/portal";
import { Icon } from "./Icon";
import { Badge, PortalStatusBadge } from "./ui";

const LOGIN_LABEL: Record<string, string> = { sso: "V2Pulse sign-in", own: "Own login", none: "No login" };

export function PortalCard({ p, compact = false }: { p: Portal; compact?: boolean }) {
  const { t } = useI18n();
  const qc = useQueryClient();
  const [showAccess, setShowAccess] = useState(false);

  const pin = useMutation({
    mutationFn: () => (p.pinned ? portalsApi.unpin(p.id) : portalsApi.pin(p.id)),
    onMutate: async () => {
      // Optimistic toggle in the directory list.
      await qc.cancelQueries({ queryKey: ["portals"] });
      const prev = qc.getQueryData(["portals"]);
      qc.setQueryData(["portals"], (old: { data: Portal[] } | undefined) =>
        old ? { ...old, data: old.data.map((x) => (x.id === p.id ? { ...x, pinned: !x.pinned } : x)) } : old,
      );
      return { prev };
    },
    onError: (_e, _v, ctx) => ctx?.prev && qc.setQueryData(["portals"], ctx.prev),
    onSettled: () => {
      qc.invalidateQueries({ queryKey: ["portals"] });
      qc.invalidateQueries({ queryKey: ["home"] });
    },
  });

  const isPlaceholder = !p.url || p.url.includes("example") || p.url.startsWith("#");

  return (
    <article className="card p-4 flex flex-col gap-2 min-w-0" aria-label={p.name}>
      <div className="flex items-start gap-3">
        <span
          className="shrink-0 flex items-center justify-center rounded-lg"
          style={{ width: 40, height: 40, background: "var(--brand-soft)", color: "var(--brand)" }}
          aria-hidden="true"
        >
          <Icon name={p.icon} size={20} />
        </span>
        <div className="min-w-0 flex-1">
          <h3 className="m-0 text-[15px] font-semibold leading-snug break-words">{p.name}</h3>
          <div className="text-xs muted truncate">
            {p.category}
            {p.owner_dept ? ` · ${p.owner_dept}` : ""}
          </div>
        </div>
        <button
          className="btn btn-sm shrink-0"
          aria-pressed={!!p.pinned}
          aria-label={`${p.pinned ? t("portals.unpin") : t("portals.pin")} ${p.name}`}
          title={p.pinned ? t("portals.unpin") : t("portals.pin")}
          onClick={() => pin.mutate()}
          style={p.pinned ? { color: "var(--brand)", borderColor: "var(--brand)" } : undefined}
        >
          <Icon name={p.pinned ? "pin" : "pin"} size={16} />
        </button>
      </div>

      {!compact && p.description && <p className="m-0 text-[13px]" style={{ color: "var(--text-2)" }}>{p.description}</p>}

      <div className="flex flex-wrap items-center gap-1.5 mt-auto pt-1">
        <PortalStatusBadge value={p.status} detail={[p.status_detail, p.status_checked_at ? `checked ${fmtAgo(p.status_checked_at)}` : null].filter(Boolean).join(" · ")} />
        {p.latency_ms != null && p.status !== "down" && <span className="text-xs muted num">{p.latency_ms} ms</span>}
        {!compact && p.network && <Badge tone="muted">{p.network === "internet" ? "Internet" : "LAN only"}</Badge>}
        {!compact && p.login && <Badge tone="muted">{LOGIN_LABEL[p.login] ?? p.login}</Badge>}
      </div>

      <div className="flex gap-2 pt-1">
        <button className="btn btn-primary flex-1" onClick={() => openPortal(p)} disabled={isPlaceholder} title={isPlaceholder ? "Link not set yet" : p.url}>
          {t("portals.open")} <Icon name="external" size={14} />
        </button>
        {!compact && p.how_to_get_access && (
          <button className="btn" aria-expanded={showAccess} onClick={() => setShowAccess((s) => !s)}>
            {t("portals.access")}
          </button>
        )}
      </div>
      {showAccess && p.how_to_get_access && (
        <p className="m-0 text-[13px] p-2 rounded-md" style={{ background: "var(--surface-2)" }}>
          {p.how_to_get_access}
        </p>
      )}
    </article>
  );
}
