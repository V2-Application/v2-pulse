import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useMemo, useState } from "react";
import { admin } from "../../api/endpoints";
import { Badge, Empty, ErrorState, errText, Spinner, TableWrap } from "../../components/ui";
import { fmtNum } from "../../lib/format";
import { useCan } from "../../lib/session";

export default function DepartmentsAdmin() {
  const can = useCan();
  const manage = can("admin.users.manage");
  const qc = useQueryClient();
  const q = useQuery({ queryKey: ["admin-departments"], queryFn: admin.departments });
  const [search, setSearch] = useState("");
  const [onlyUnmapped, setOnlyUnmapped] = useState(false);
  const [saving, setSaving] = useState<string | null>(null);
  const [msg, setMsg] = useState<{ tone: "ok" | "bad"; text: string } | null>(null);

  const rows = useMemo(() => {
    const s = search.trim().toLowerCase();
    return [...(q.data?.data ?? [])]
      .filter((r) => (!onlyUnmapped || !r.portal_dept_code) && (!s || r.hr_department_name.toLowerCase().includes(s)))
      .sort((a, b) => Number(!!a.portal_dept_code) - Number(!!b.portal_dept_code) || b.employees - a.employees);
  }, [q.data, search, onlyUnmapped]);

  if (q.isLoading) return <Spinner />;
  if (q.isError) return <ErrorState error={q.error} onRetry={() => q.refetch()} />;
  const funcs = q.data?.functional_departments ?? [];
  const unmapped = (q.data?.data ?? []).filter((r) => !r.portal_dept_code).length;

  const change = async (id: string | number, code: string | null, name: string) => {
    setSaving(String(id));
    setMsg(null);
    try {
      await admin.setDepartment(id, code);
      setMsg({ tone: "ok", text: `${name} → ${code ?? "unmapped"}.` });
      await qc.invalidateQueries({ queryKey: ["admin-departments"] });
    } catch (e) {
      setMsg({ tone: "bad", text: errText(e) });
    } finally {
      setSaving(null);
    }
  };

  return (
    <div>
      <p className="muted mt-0">The mapping decides which department's Control Tower reports and report tree an employee sees.</p>
      <div className="flex flex-wrap items-center gap-2 mb-3">
        <input className="input max-w-xs" type="search" placeholder="Search HR departments" aria-label="Search HR departments" value={search} onChange={(e) => setSearch(e.target.value)} />
        <button className="chip" aria-pressed={onlyUnmapped} onClick={() => setOnlyUnmapped((v) => !v)}>
          Only unmapped
        </button>
        {unmapped > 0 && <Badge tone="warn">{fmtNum(unmapped)} unmapped</Badge>}
      </div>
      {msg && (
        <div className="card p-3 mb-3" role={msg.tone === "bad" ? "alert" : "status"} style={{ background: msg.tone === "bad" ? "var(--bad-soft)" : "var(--ok-soft)" }}>
          {msg.text}
        </div>
      )}
      {rows.length === 0 ? (
        <Empty />
      ) : (
        <TableWrap>
          <table className="data">
            <thead>
              <tr>
                <th scope="col">HR department</th>
                <th scope="col" className="num">Employees</th>
                <th scope="col">V2Pulse department</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((r) => (
                <tr key={String(r.hr_department_id)}>
                  <td>
                    <span className="font-semibold">{r.hr_department_name}</span>
                    <span className="text-xs muted"> · {r.hr_department_id}</span>
                  </td>
                  <td className="num">{fmtNum(r.employees)}</td>
                  <td>
                    {manage ? (
                      <select
                        className="select"
                        style={{ maxWidth: 260 }}
                        aria-label={`Department for ${r.hr_department_name}`}
                        value={r.portal_dept_code ?? ""}
                        disabled={saving === String(r.hr_department_id)}
                        onChange={(e) => change(r.hr_department_id, e.target.value || null, r.hr_department_name)}
                      >
                        <option value="">— Unmapped —</option>
                        {funcs.map((f) => (
                          <option key={f.code} value={f.code}>
                            {f.name} ({f.code})
                          </option>
                        ))}
                      </select>
                    ) : r.portal_dept_code ? (
                      r.portal_dept_code
                    ) : (
                      <Badge tone="warn">unmapped</Badge>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </TableWrap>
      )}
    </div>
  );
}
