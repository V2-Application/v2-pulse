import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { library } from "../../api/endpoints";
import type { Report, ReportWrite } from "../../api/types";
import { Icon } from "../../components/Icon";
import { Badge, Empty, ErrorState, errText, Field, Modal, RolePicker, Spinner, TableWrap } from "../../components/ui";
import { useRoleOptions } from "../../lib/roles";

const KINDS: { v: string; label: string; field?: keyof ReportWrite; fieldLabel?: string }[] = [
  { v: "table", label: "Table (query)", field: "query_code", fieldLabel: "Query code (gateway catalog)" },
  { v: "link", label: "Link", field: "url", fieldLabel: "URL" },
  { v: "portal", label: "Portal", field: "portal_code", fieldLabel: "Portal code" },
  { v: "file", label: "File", field: "file_path", fieldLabel: "File path on the server" },
  { v: "control_tower", label: "Control Tower report", field: "ct_report_id", fieldLabel: "Control Tower report id" },
];

const DEPTS = ["HR", "SOURCING", "WAREHOUSE", "MERCH", "FINANCE", "RETAIL_OPS", "CRM", "PLATFORM", "IT_ADMIN"];

const EMPTY: ReportWrite = {
  code: "",
  name: "",
  description: "",
  layer: "central",
  owner_dept: "PLATFORM",
  kind: "table",
  query_code: "",
  url: "",
  portal_code: "",
  file_path: "",
  ct_report_id: "",
  status: "draft",
  audience_roles: [],
  tags: [],
};

export default function ReportsCatalogAdmin() {
  const qc = useQueryClient();
  const [f, setF] = useState({ q: "", kind: "", layer: "", owner_dept: "" });
  const q = useQuery({ queryKey: ["catalog", f], queryFn: () => library.catalog(f) });
  const [editing, setEditing] = useState<Report | "new" | null>(null);
  const [msg, setMsg] = useState<string | null>(null);
  const rows = q.data?.data ?? [];

  return (
    <div>
      <div className="flex flex-wrap items-end gap-2 mb-3">
        <input className="input max-w-xs" type="search" placeholder="Search code or name" aria-label="Search" value={f.q} onChange={(e) => setF({ ...f, q: e.target.value })} />
        <select className="select w-40" aria-label="Kind" value={f.kind} onChange={(e) => setF({ ...f, kind: e.target.value })}>
          <option value="">Any kind</option>
          {KINDS.map((k) => (
            <option key={k.v} value={k.v}>
              {k.label}
            </option>
          ))}
        </select>
        <select className="select w-36" aria-label="Layer" value={f.layer} onChange={(e) => setF({ ...f, layer: e.target.value })}>
          <option value="">Any layer</option>
          <option value="central">Central</option>
          <option value="department">Department</option>
        </select>
        <select className="select w-40" aria-label="Owner department" value={f.owner_dept} onChange={(e) => setF({ ...f, owner_dept: e.target.value })}>
          <option value="">Any department</option>
          {DEPTS.map((d) => (
            <option key={d}>{d}</option>
          ))}
        </select>
        <button className="btn btn-primary ml-auto" onClick={() => setEditing("new")}>
          <Icon name="plus" /> New report
        </button>
      </div>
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
                <th scope="col">Report</th>
                <th scope="col">Kind</th>
                <th scope="col">Layer</th>
                <th scope="col">Owner</th>
                <th scope="col">Status</th>
                <th scope="col">Audience</th>
                <th scope="col">
                  <span className="sr-only">Actions</span>
                </th>
              </tr>
            </thead>
            <tbody>
              {rows.map((r) => (
                <tr key={r.code}>
                  <td>
                    <Link to={`/reports/view/${encodeURIComponent(r.code)}`} className="font-semibold">
                      {r.name}
                    </Link>
                    <div className="text-xs muted">{r.code}</div>
                  </td>
                  <td className="text-[13px]">{r.kind}</td>
                  <td className="text-[13px]">{r.layer}</td>
                  <td className="text-[13px]">{r.owner_dept}</td>
                  <td>
                    <Badge tone={r.status === "live" ? "ok" : r.status === "deprecated" ? "muted" : "info"}>{r.status}</Badge>
                  </td>
                  <td className="text-xs">{r.audience_roles?.length ? r.audience_roles.join(", ") : "Everyone"}</td>
                  <td>
                    <button className="btn btn-sm" onClick={() => setEditing(r)}>
                      Edit
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </TableWrap>
      )}
      <ReportForm
        open={editing !== null}
        initial={editing === "new" ? null : editing}
        onClose={() => setEditing(null)}
        onSaved={(n) => {
          setMsg(`Saved ${n}.`);
          qc.invalidateQueries({ queryKey: ["catalog"] });
        }}
      />
    </div>
  );
}

function ReportForm({ open, initial, onClose, onSaved }: { open: boolean; initial: Report | null; onClose: () => void; onSaved: (name: string) => void }) {
  const roles = useRoleOptions();
  const [v, setV] = useState<ReportWrite>(EMPTY);
  const [tags, setTags] = useState("");
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (!open) return;
    const base: ReportWrite = initial
      ? {
          ...EMPTY,
          code: initial.code,
          name: initial.name,
          description: initial.description ?? "",
          layer: initial.layer,
          owner_dept: initial.owner_dept ?? "",
          kind: initial.kind,
          query_code: initial.query_code ?? "",
          url: initial.url ?? "",
          portal_code: initial.portal_code ?? "",
          file_path: initial.file_path ?? "",
          ct_report_id: initial.ct_report_id ?? "",
          status: initial.status,
          audience_roles: initial.audience_roles ?? [],
          tags: initial.tags ?? [],
        }
      : EMPTY;
    setV(base);
    setTags(base.tags.join(", "));
    setErr(null);
  }, [open, initial]);

  const kind = KINDS.find((k) => k.v === v.kind) ?? KINDS[0];
  const set = <K extends keyof ReportWrite>(k: K, val: ReportWrite[K]) => setV((s) => ({ ...s, [k]: val }));

  const save = async () => {
    if (!v.code.trim() || !v.name.trim()) return setErr("Code and name are required.");
    if (kind.field && !String(v[kind.field] ?? "").trim()) return setErr(`${kind.fieldLabel} is required for this kind.`);
    setBusy(true);
    setErr(null);
    // Send only the field that belongs to the chosen kind.
    const body: ReportWrite = {
      ...v,
      code: v.code.trim().toUpperCase(),
      query_code: v.kind === "table" ? v.query_code : null,
      url: v.kind === "link" || v.kind === "control_tower" ? v.url || null : null,
      portal_code: v.kind === "portal" ? v.portal_code : null,
      file_path: v.kind === "file" ? v.file_path : null,
      ct_report_id: v.kind === "control_tower" ? v.ct_report_id : null,
      tags: tags
        .split(",")
        .map((s) => s.trim())
        .filter(Boolean),
    };
    try {
      if (initial) await library.adminUpdate(initial.code, body);
      else await library.adminCreate(body);
      onSaved(body.name);
      onClose();
    } catch (e) {
      setErr(errText(e));
    } finally {
      setBusy(false);
    }
  };

  return (
    <Modal
      open={open}
      onClose={onClose}
      wide
      title={initial ? `Edit ${initial.name}` : "New report"}
      footer={
        <>
          <button className="btn" onClick={onClose}>
            Cancel
          </button>
          <button className="btn btn-primary" onClick={save} disabled={busy}>
            Save
          </button>
        </>
      }
    >
      <div className="grid gap-x-4 md:grid-cols-2">
        <Field label="Code (unique)" htmlFor="r-code">
          <input id="r-code" className="input" value={v.code} disabled={!!initial} onChange={(e) => set("code", e.target.value.toUpperCase().replace(/[^A-Z0-9_]/g, "_"))} />
        </Field>
        <Field label="Name" htmlFor="r-name">
          <input id="r-name" className="input" value={v.name} onChange={(e) => set("name", e.target.value)} />
        </Field>
        <Field label="Layer" htmlFor="r-layer">
          <select id="r-layer" className="select" value={v.layer} onChange={(e) => set("layer", e.target.value)}>
            <option value="central">Central (certified)</option>
            <option value="department">Department</option>
          </select>
        </Field>
        <Field label="Owner department" htmlFor="r-dept">
          <input id="r-dept" className="input" list="r-depts" value={v.owner_dept} onChange={(e) => set("owner_dept", e.target.value.toUpperCase())} />
          <datalist id="r-depts">
            {DEPTS.map((d) => (
              <option key={d} value={d} />
            ))}
          </datalist>
        </Field>
        <Field label="Kind" htmlFor="r-kind">
          <select id="r-kind" className="select" value={v.kind} onChange={(e) => set("kind", e.target.value)}>
            {KINDS.map((k) => (
              <option key={k.v} value={k.v}>
                {k.label}
              </option>
            ))}
          </select>
        </Field>
        {kind.field && (
          <Field label={kind.fieldLabel!} htmlFor="r-field">
            <input id="r-field" className="input" value={String(v[kind.field] ?? "")} onChange={(e) => set(kind.field!, e.target.value as never)} />
          </Field>
        )}
        {v.kind === "control_tower" && (
          <Field label="Report URL (optional)" htmlFor="r-url2">
            <input id="r-url2" className="input" type="url" value={v.url ?? ""} onChange={(e) => set("url", e.target.value)} />
          </Field>
        )}
        <Field label="Status" htmlFor="r-status">
          <select id="r-status" className="select" value={v.status} onChange={(e) => set("status", e.target.value)}>
            <option value="draft">Draft</option>
            <option value="live">Live</option>
            <option value="deprecated">Deprecated</option>
          </select>
        </Field>
        <Field label="Tags (comma separated)" htmlFor="r-tags">
          <input id="r-tags" className="input" value={tags} onChange={(e) => setTags(e.target.value)} />
        </Field>
      </div>
      <Field label="Description" htmlFor="r-desc">
        <textarea id="r-desc" className="input" rows={2} value={v.description} onChange={(e) => set("description", e.target.value)} />
      </Field>
      <Field label="Audience roles (none = everyone who can see the folder)">
        <RolePicker roles={roles} value={v.audience_roles} onChange={(r) => set("audience_roles", r)} />
      </Field>
      {err && (
        <p role="alert" style={{ color: "var(--bad)" }}>
          {err}
        </p>
      )}
    </Modal>
  );
}
