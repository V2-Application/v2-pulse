import { useEffect, useRef, type ReactNode } from "react";
import { ApiError } from "../api/client";
import type { Freshness, Meta, PortalStatus } from "../api/types";
import { useI18n } from "../i18n";
import { fmtAgo, fmtDateTime } from "../lib/format";
import { Icon } from "./Icon";

type Tone = "ok" | "warn" | "bad" | "info" | "muted";

export function Badge({ tone, children, title }: { tone: Tone; children: ReactNode; title?: string }) {
  return (
    <span className={`badge tone-${tone}`} title={title}>
      <span className="dot" aria-hidden="true" />
      {children}
    </span>
  );
}

const FRESH_TONE: Record<Freshness, Tone> = { ok: "ok", stale: "warn", late: "bad", unknown: "muted" };

export function FreshnessBadge({ value }: { value?: Freshness | string | null }) {
  const { t } = useI18n();
  const v = (value && value in FRESH_TONE ? value : "unknown") as Freshness;
  return <Badge tone={FRESH_TONE[v]}>{t(`fresh.${v}` as "fresh.ok")}</Badge>;
}

const CT_TONE: Record<string, Tone> = {
  FAILED: "bad",
  STUCK: "bad",
  STALE: "warn",
  LATE: "warn",
  PARTIAL: "warn",
  WARN: "warn",
  SUSPENDED: "muted",
  RUNNING: "info",
  OK: "ok",
  SUCCEEDED: "ok",
  SUCCESS: "ok",
  UNMONITORED: "muted",
  RETIRED: "muted",
  SKIPPED: "muted",
  SCHEDULED: "info",
  EXECUTING: "info",
  CANCELLED: "bad",
  FAILED_AND_AUTO_SUSPENDED: "bad",
  ok: "ok",
  rejected: "warn",
  failed: "bad",
  running: "info",
};

const CT_LABEL: Record<string, string> = {
  FAILED: "Failed",
  STUCK: "Stuck",
  STALE: "Stale",
  LATE: "Late",
  PARTIAL: "Partial",
  WARN: "Warning",
  SUSPENDED: "Suspended",
  RUNNING: "Running",
  OK: "OK",
  SUCCEEDED: "Succeeded",
  SUCCESS: "Success",
  UNMONITORED: "Unmonitored",
  RETIRED: "Retired",
  SKIPPED: "Skipped",
  SCHEDULED: "Scheduled",
  EXECUTING: "Executing",
  CANCELLED: "Cancelled",
  FAILED_AND_AUTO_SUSPENDED: "Failed, suspended",
  ok: "OK",
  rejected: "Rejected",
  failed: "Failed",
  running: "Running",
};

export function StatusBadge({ value }: { value?: string | null }) {
  const v = value || "UNMONITORED";
  return <Badge tone={CT_TONE[v] ?? "muted"}>{CT_LABEL[v] ?? v}</Badge>;
}

const PORTAL_TONE: Record<PortalStatus, Tone> = { up: "ok", down: "bad", degraded: "warn", unknown: "muted", unchecked: "muted" };

export function PortalStatusBadge({ value, detail }: { value?: PortalStatus | null; detail?: string | null }) {
  const { t } = useI18n();
  const v = (value ?? "unchecked") as PortalStatus;
  return (
    <Badge tone={PORTAL_TONE[v] ?? "muted"} title={detail ?? undefined}>
      {t(`status.${v}` as "status.up")}
    </Badge>
  );
}

/** "As of 13-Oct-2026 07:30 IST · Fresh" — shown on every data view. */
export function AsOf({ meta, asOf, freshness }: { meta?: Meta; asOf?: string | null; freshness?: Freshness | string | null }) {
  const { t } = useI18n();
  const ts = asOf ?? meta?.as_of ?? null;
  const fr = freshness ?? meta?.freshness ?? (ts ? undefined : "unknown");
  return (
    <span className="inline-flex flex-wrap items-center gap-2 text-xs muted">
      <span title={ts ? fmtDateTime(ts) : undefined}>
        {t("common.as_of")} {ts ? `${fmtDateTime(ts)} (${fmtAgo(ts)})` : "—"}
      </span>
      {fr && <FreshnessBadge value={fr} />}
    </span>
  );
}

export function Spinner({ label }: { label?: string }) {
  const { t } = useI18n();
  return (
    <div role="status" aria-live="polite" className="flex items-center gap-2 py-6 muted">
      <svg width="18" height="18" viewBox="0 0 24 24" className="animate-spin" aria-hidden="true">
        <circle cx="12" cy="12" r="9" stroke="currentColor" strokeWidth="3" fill="none" opacity="0.25" />
        <path d="M21 12a9 9 0 0 0-9-9" stroke="currentColor" strokeWidth="3" fill="none" />
      </svg>
      {label ?? t("common.loading")}
    </div>
  );
}

export function ErrorState({ error, onRetry }: { error: unknown; onRetry?: () => void }) {
  const { t } = useI18n();
  const e = error instanceof ApiError ? error : null;
  if (e?.status === 403) {
    return (
      <div className="card p-6" role="alert">
        <p className="font-semibold">{t("common.no_access")}</p>
        {e.problem.detail && <p className="muted mt-1">{e.problem.detail}</p>}
      </div>
    );
  }
  return (
    <div className="card p-6" role="alert">
      <p className="font-semibold flex items-center gap-2" style={{ color: "var(--bad)" }}>
        <Icon name="alert" /> {e?.problem.title ?? t("common.error")}
      </p>
      <p className="muted mt-1">{e?.problem.detail ?? (error instanceof Error ? error.message : String(error))}</p>
      {e?.problem.trace_id && <p className="muted mt-1 text-xs">Trace: {e.problem.trace_id}</p>}
      {onRetry && (
        <button className="btn mt-3" onClick={onRetry}>
          {t("common.retry")}
        </button>
      )}
    </div>
  );
}

export function Empty({ children }: { children?: ReactNode }) {
  const { t } = useI18n();
  return <div className="py-8 text-center muted">{children ?? t("common.empty")}</div>;
}

export function PageHeader({ title, subtitle, actions }: { title: string; subtitle?: ReactNode; actions?: ReactNode }) {
  useEffect(() => {
    document.title = `${title} · V2Pulse`;
  }, [title]);
  return (
    <header className="flex flex-wrap items-start justify-between gap-3 mb-4">
      <div className="min-w-0">
        <h1 className="text-xl font-semibold m-0">{title}</h1>
        {subtitle && <div className="muted mt-1">{subtitle}</div>}
      </div>
      {actions && <div className="flex flex-wrap gap-2">{actions}</div>}
    </header>
  );
}

export function Tabs<T extends string>({
  tabs,
  value,
  onChange,
  label,
}: {
  tabs: { key: T; label: string }[];
  value: T;
  onChange: (k: T) => void;
  label: string;
}) {
  return (
    <div role="tablist" aria-label={label} className="flex gap-1 border-b mb-4 overflow-x-auto overflow-y-hidden" style={{ borderColor: "var(--border)" }}>
      {tabs.map((tb) => (
        <button
          key={tb.key}
          role="tab"
          aria-selected={value === tb.key}
          className="px-3 py-2 -mb-px whitespace-nowrap"
          style={{
            borderBottom: `2px solid ${value === tb.key ? "var(--brand)" : "transparent"}`,
            color: value === tb.key ? "var(--text)" : "var(--text-2)",
            fontWeight: value === tb.key ? 600 : 500,
            background: "transparent",
            minHeight: 40,
            cursor: "pointer",
          }}
          onClick={() => onChange(tb.key)}
        >
          {tb.label}
        </button>
      ))}
    </div>
  );
}

/** Right-side panel; full screen on phones. Escape and the backdrop close it. */
export function Drawer({ open, onClose, title, children }: { open: boolean; onClose: () => void; title: string; children: ReactNode }) {
  const { t } = useI18n();
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!open) return;
    const prev = document.activeElement as HTMLElement | null;
    ref.current?.focus();
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => {
      window.removeEventListener("keydown", onKey);
      prev?.focus();
    };
  }, [open, onClose]);
  if (!open) return null;
  return (
    <div className="fixed inset-0 z-50 flex justify-end" role="dialog" aria-modal="true" aria-label={title}>
      <div className="absolute inset-0" style={{ background: "rgb(0 0 0 / 35%)" }} onClick={onClose} />
      <div
        ref={ref}
        tabIndex={-1}
        className="relative h-full w-full md:w-[640px] overflow-y-auto p-5"
        style={{ background: "var(--surface)", borderLeft: "1px solid var(--border)" }}
      >
        <div className="flex items-center justify-between gap-2 mb-4">
          <h2 className="text-lg font-semibold m-0">{title}</h2>
          <button className="btn btn-sm" onClick={onClose} aria-label={t("common.close")}>
            <Icon name="x" />
          </button>
        </div>
        {children}
      </div>
    </div>
  );
}

export function Field({ label, children, htmlFor }: { label: string; children: ReactNode; htmlFor?: string }) {
  return (
    <div className="mb-3">
      <label className="label" htmlFor={htmlFor}>
        {label}
      </label>
      {children}
    </div>
  );
}

export function Card({ title, children, actions, className }: { title?: ReactNode; children: ReactNode; actions?: ReactNode; className?: string }) {
  return (
    <section className={`card p-4 ${className ?? ""}`}>
      {(title || actions) && (
        <div className="flex items-center justify-between gap-2 mb-3">
          {title && <h2 className="text-base font-semibold m-0">{title}</h2>}
          {actions}
        </div>
      )}
      {children}
    </section>
  );
}

export function TableWrap({ children }: { children: ReactNode }) {
  return <div className="overflow-x-auto card" style={{ maxWidth: "100%" }}>{children}</div>;
}

/** Centred dialog for forms. Escape and the backdrop close it; focus returns to the opener. */
export function Modal({
  open,
  onClose,
  title,
  children,
  footer,
  wide,
}: {
  open: boolean;
  onClose: () => void;
  title: string;
  children: ReactNode;
  footer?: ReactNode;
  wide?: boolean;
}) {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!open) return;
    const prev = document.activeElement as HTMLElement | null;
    const first = ref.current?.querySelector<HTMLElement>("input, textarea, select, button");
    (first ?? ref.current)?.focus();
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => {
      window.removeEventListener("keydown", onKey);
      prev?.focus();
    };
  }, [open, onClose]);
  if (!open) return null;
  return (
    <div className="fixed inset-0 z-50 flex items-start justify-center p-3 md:p-6 overflow-y-auto" role="dialog" aria-modal="true" aria-label={title}>
      <div className="fixed inset-0" style={{ background: "rgb(0 0 0 / 35%)" }} onClick={onClose} />
      <div ref={ref} tabIndex={-1} className={`relative card w-full ${wide ? "max-w-4xl" : "max-w-lg"} p-5 mt-[5vh]`}>
        <div className="flex items-center justify-between gap-2 mb-4">
          <h2 className="text-lg font-semibold m-0">{title}</h2>
          <button className="btn btn-sm" onClick={onClose} aria-label="Close">
            <Icon name="x" />
          </button>
        </div>
        {children}
        {footer && <div className="flex flex-wrap justify-end gap-2 mt-4">{footer}</div>}
      </div>
    </div>
  );
}

export function errText(e: unknown): string {
  if (e instanceof ApiError) return e.problem.detail || e.problem.title;
  return e instanceof Error ? e.message : String(e);
}

/** Multi-select of role codes as toggle chips. Empty selection = everyone. */
export function RolePicker({ roles, value, onChange }: { roles: { code: string; name?: string }[]; value: string[]; onChange: (v: string[]) => void }) {
  return (
    <div className="flex flex-wrap gap-1.5" role="group" aria-label="Audience roles">
      {roles.map((r) => {
        const on = value.includes(r.code);
        return (
          <button
            type="button"
            key={r.code}
            className="chip"
            aria-pressed={on}
            title={r.name}
            onClick={() => onChange(on ? value.filter((x) => x !== r.code) : [...value, r.code])}
          >
            {r.code}
          </button>
        );
      })}
      {value.length === 0 && <span className="text-xs muted self-center">Everyone</span>}
    </div>
  );
}
