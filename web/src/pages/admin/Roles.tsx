import { useQuery } from "@tanstack/react-query";
import { admin, unwrap } from "../../api/endpoints";
import type { Role, RoleRule } from "../../api/types";
import { Badge, Card, ErrorState, Spinner, TableWrap } from "../../components/ui";
import { fmtNum } from "../../lib/format";

export default function RolesAdmin() {
  const q = useQuery({ queryKey: ["admin-roles"], queryFn: admin.roles });
  if (q.isLoading) return <Spinner />;
  if (q.isError) return <ErrorState error={q.error} onRetry={() => q.refetch()} />;
  const roles = unwrap<Role[]>(q.data!).data as Role[];
  return (
    <div>
      <p className="muted mt-0">Roles are defined by each module. Assign them to people from the Users tab.</p>
      <TableWrap>
        <table className="data">
          <thead>
            <tr>
              <th scope="col">Role</th>
              <th scope="col">Description</th>
              <th scope="col">Permissions</th>
              <th scope="col" className="num">Users</th>
            </tr>
          </thead>
          <tbody>
            {roles.map((r) => (
              <tr key={r.code}>
                <td>
                  <div className="font-semibold">{r.code}</div>
                  <div className="text-xs muted">{r.name}</div>
                </td>
                <td className="text-[13px]">{r.description || "—"}</td>
                <td>
                  <div className="flex flex-wrap gap-1">
                    {r.permissions.map((p) => (
                      <code key={p} className="text-xs px-1.5 rounded" style={{ background: "var(--surface-2)" }}>
                        {p}
                      </code>
                    ))}
                  </div>
                </td>
                <td className="num">{fmtNum(r.user_count)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </TableWrap>
      <RoleRules />
    </div>
  );
}

function matchChips(m: Record<string, unknown>): string[] {
  return Object.entries(m).map(([k, v]) => `${k}=${Array.isArray(v) ? v.join(", ") : typeof v === "object" && v !== null ? JSON.stringify(v) : String(v)}`);
}

function RoleRules() {
  const q = useQuery({ queryKey: ["admin-role-rules"], queryFn: admin.roleRules });
  return (
    <Card title="Role rules" className="mt-4">
      <p className="muted mt-0 text-[13px]">Roles granted automatically from HRMS data at each directory sync. Read-only here; lower priority runs first.</p>
      {q.isLoading && <Spinner />}
      {q.isError && <ErrorState error={q.error} />}
      {q.data && (
        <div className="overflow-x-auto">
          <table className="data">
            <thead>
              <tr>
                <th scope="col" className="num">Priority</th>
                <th scope="col">Role</th>
                <th scope="col">When</th>
                <th scope="col">Note</th>
                <th scope="col" className="num">Holders</th>
              </tr>
            </thead>
            <tbody>
              {[...(q.data.data as RoleRule[])].sort((a, b) => a.priority - b.priority).map((x) => (
                <tr key={String(x.id)} style={{ opacity: x.is_active ? 1 : 0.55 }}>
                  <td className="num">{x.priority}</td>
                  <td className="font-semibold whitespace-nowrap">
                    {x.role_code} {!x.is_active && <Badge tone="muted">inactive</Badge>}
                  </td>
                  <td>
                    <div className="flex flex-wrap gap-1">
                      {matchChips(x.match).map((c) => (
                        <code key={c} className="text-xs px-1.5 rounded" style={{ background: "var(--surface-2)" }}>
                          {c}
                        </code>
                      ))}
                    </div>
                  </td>
                  <td className="text-[13px]">{x.note || "—"}</td>
                  <td className="num">{fmtNum(x.holders)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </Card>
  );
}
