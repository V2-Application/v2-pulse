import type { AccessLog, ActionLog } from "../api/types";
import { fmtDateTime } from "../lib/format";
import { Badge, Empty } from "./ui";

export type ActivityRow = ({ type: "action" } & ActionLog) | ({ type: "view" } & AccessLog);

export function outcomeTone(o?: string | null): "ok" | "warn" | "bad" | "muted" {
  return o === "ok" ? "ok" : o === "denied" ? "warn" : o === "failed" ? "bad" : "muted";
}

export function httpTone(s?: number | null): "ok" | "warn" | "bad" | "muted" {
  if (!s) return "muted";
  return s < 300 ? "ok" : s < 500 ? "warn" : "bad";
}

/** A merged, newest-first list of actions and page views. */
export function ActivityList({ rows }: { rows: ActivityRow[] }) {
  if (!rows.length) return <Empty>No activity recorded yet.</Empty>;
  return (
    <div className="overflow-x-auto">
      <table className="data">
        <thead>
          <tr>
            <th scope="col">When</th>
            <th scope="col">Type</th>
            <th scope="col">What</th>
            <th scope="col">Result</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.type + r.id}>
              <td className="text-xs whitespace-nowrap">{fmtDateTime(r.ts, false)}</td>
              <td>
                <Badge tone={r.type === "action" ? "info" : "muted"}>{r.type === "action" ? "Action" : r.kind === "api" ? "API" : "View"}</Badge>
              </td>
              <td className="text-[13px]">
                {r.type === "action" ? (
                  <>
                    <span className="font-semibold">{r.action}</span>
                    {r.object_type && (
                      <span className="muted">
                        {" "}
                        · {r.object_type}
                        {r.object_id ? ` ${r.object_id}` : ""}
                      </span>
                    )}
                  </>
                ) : (
                  <span className="break-all">
                    {r.method && r.kind === "api" ? `${r.method} ` : ""}
                    {r.path}
                  </span>
                )}
              </td>
              <td>
                {r.type === "action" ? (
                  <Badge tone={outcomeTone(r.outcome)}>{r.outcome}</Badge>
                ) : r.status ? (
                  <Badge tone={httpTone(r.status)}>{r.status}</Badge>
                ) : (
                  <span className="muted">—</span>
                )}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function mergeActivity(actions: ActionLog[], access: AccessLog[]): ActivityRow[] {
  return [
    ...actions.map((a) => ({ ...a, type: "action" as const })),
    ...access.map((a) => ({ ...a, type: "view" as const })),
  ].sort((a, b) => (a.ts < b.ts ? 1 : a.ts > b.ts ? -1 : 0));
}
