// Display formatting. Values from the API are UTC ISO strings; everything is shown in IST.

const IST = "Asia/Kolkata";
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

function parts(d: Date) {
  const f = new Intl.DateTimeFormat("en-GB", {
    timeZone: IST,
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    hour12: false,
  });
  const o: Record<string, string> = {};
  for (const p of f.formatToParts(d)) o[p.type] = p.value;
  return o;
}

export function toDate(v: string | null | undefined): Date | null {
  if (!v) return null;
  // A naive timestamp (no zone) from the legacy collector is IST by convention.
  const hasZone = /[zZ]|[+-]\d\d:?\d\d$/.test(v);
  const d = new Date(hasZone || v.length <= 10 ? v : v + "+05:30");
  return isNaN(d.getTime()) ? null : d;
}

/** 13-Oct-2026 */
export function fmtDate(v: string | null | undefined): string {
  const d = toDate(v);
  if (!d) return "—";
  const p = parts(d);
  return `${p.day}-${MONTHS[Number(p.month) - 1]}-${p.year}`;
}

/** 13-Oct-2026 07:30 IST */
export function fmtDateTime(v: string | null | undefined, withZone = true): string {
  const d = toDate(v);
  if (!d) return "—";
  const p = parts(d);
  const hh = p.hour === "24" ? "00" : p.hour;
  return `${p.day}-${MONTHS[Number(p.month) - 1]}-${p.year} ${hh}:${p.minute}${withZone ? " IST" : ""}`;
}

/** "5 min ago", "3 h ago", "2 d ago" */
export function fmtAgo(v: string | null | undefined, now = Date.now()): string {
  const d = toDate(v);
  if (!d) return "—";
  const s = Math.round((now - d.getTime()) / 1000);
  if (s < 0) return "just now";
  if (s < 60) return `${s}s ago`;
  if (s < 3600) return `${Math.round(s / 60)} min ago`;
  if (s < 86400 * 2) return `${(s / 3600).toFixed(s < 36000 ? 1 : 0)} h ago`;
  return `${Math.round(s / 86400)} d ago`;
}

const inr = new Intl.NumberFormat("en-IN");

/** Indian digit grouping: 12,34,567 */
export function fmtNum(v: number | null | undefined, digits = 0): string {
  if (v === null || v === undefined || isNaN(v)) return "—";
  return digits
    ? new Intl.NumberFormat("en-IN", { minimumFractionDigits: digits, maximumFractionDigits: digits }).format(v)
    : inr.format(Math.round(v));
}

/** Lakh / crore short form: ₹12.3 L, ₹4.56 Cr */
export function fmtLakhCrore(v: number | null | undefined, currency = true): string {
  if (v === null || v === undefined || isNaN(v)) return "—";
  const sign = v < 0 ? "-" : "";
  const a = Math.abs(v);
  const pre = currency ? "₹" : "";
  if (a >= 1e7) return `${sign}${pre}${(a / 1e7).toFixed(2)} Cr`;
  if (a >= 1e5) return `${sign}${pre}${(a / 1e5).toFixed(1)} L`;
  return `${sign}${pre}${inr.format(Math.round(a))}`;
}

export function fmtDuration(sec: number | null | undefined): string {
  if (sec === null || sec === undefined) return "—";
  if (sec < 60) return `${Math.round(sec)}s`;
  if (sec < 3600) return `${Math.floor(sec / 60)}m ${Math.round(sec % 60)}s`;
  return `${Math.floor(sec / 3600)}h ${Math.round((sec % 3600) / 60)}m`;
}
