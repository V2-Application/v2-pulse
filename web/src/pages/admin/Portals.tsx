import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { admin, unwrap } from "../../api/endpoints";
import type { AdminPortal, PortalWrite } from "../../api/types";
import { Icon, ICON_NAMES } from "../../components/Icon";
import { Badge, ErrorState, errText, Field, Modal, PortalStatusBadge, RolePicker, Spinner, TableWrap } from "../../components/ui";
import { fmtAgo } from "../../lib/format";
import { useRoleOptions } from "../../lib/roles";

const EMPTY: PortalWrite = {
  code: "",
  name: "",
  description: "",
  category: "",
  url: "",
  health_url: "",
  owner_dept: "",
  owner_name: "",
  login: "own",
  network: "lan",
  icon: "tile",
  tags: [],
  audience_roles: [],
  how_to_get_access: "",
  is_active: true,
  sort_order: 100,
};

export default function PortalsAdmin() {
  const qc = useQueryClient();
  const q = useQuery({ queryKey: ["admin-portals"], queryFn: admin.portals });
  const [editing, setEditing] = useState<AdminPortal | "new" | null>(null);
  const [msg, setMsg] = useState<{ tone: "ok" | "bad"; text: string } | null>(null);

  const reload = () => {
    qc.invalidateQueries({ queryKey: ["admin-portals"] });
    qc.invalidateQueries({ queryKey: ["portals"] });
  };

  const check = async (p: AdminPortal) => {
    setMsg(null);
    try {
      await admin.checkPortal(p.id);
      setMsg({ tone: "ok", text: `Checked ${p.name}.` });
      reload();
    } catch (e) {
      setMsg({ tone: "bad", text: errText(e) });
    }
  };

  if (q.isLoading) return <Spinner />;
  if (q.isError) return <ErrorState error={q.error} onRetry={() => q.refetch()} />;
  const rows = unwrap<AdminPortal[]>(q.data!).data as AdminPortal[];
  const categories = Array.from(new Set(rows.map((r) => r.category))).sort();

  return (
    <div>
      <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
        <p className="muted m-0">{rows.length} portals. Inactive portals are hidden from everyone.</p>
        <button className="btn btn-primary" onClick={() => setEditing("new")}>
          <Icon name="plus" /> Add portal
        </button>
      </div>
      {msg && (
        <div className="card p-3 mb-3" role={msg.tone === "bad" ? "alert" : "status"} style={{ background: msg.tone === "bad" ? "var(--bad-soft)" : "var(--ok-soft)" }}>
          {msg.text}
        </div>
      )}
      <TableWrap>
        <table className="data">
          <thead>
            <tr>
              <th scope="col">Portal</th>
              <th scope="col">Category</th>
              <th scope="col">URL</th>
              <th scope="col">Audience</th>
              <th scope="col">Status</th>
              <th scope="col">
                <span className="sr-only">Actions</span>
              </th>
            </tr>
          </thead>
          <tbody>
            {rows.map((p) => (
              <tr key={p.id} style={{ opacity: p.is_active ? 1 : 0.6 }}>
                <td>
                  <div className="font-semibold flex items-center gap-2">
                    <Icon name={p.icon} size={16} /> {p.name}
                  </div>
                  <div className="text-xs muted">
                    {p.code} · {p.owner_dept || "—"} {!p.is_active && <Badge tone="muted">inactive</Badge>}
                  </div>
                </td>
                <td className="text-[13px]">{p.category}</td>
                <td className="text-xs break-all" style={{ maxWidth: 260 }}>
                  {p.url}
                </td>
                <td className="text-xs">{p.audience_roles.length ? p.audience_roles.join(", ") : "Everyone"}</td>
                <td>
                  <PortalStatusBadge value={p.status} detail={p.status_detail} />
                  {p.status_checked_at && <div className="text-xs muted">{fmtAgo(p.status_checked_at)}</div>}
                </td>
                <td className="whitespace-nowrap">
                  <button className="btn btn-sm" onClick={() => setEditing(p)}>
                    Edit
                  </button>{" "}
                  <button className="btn btn-sm" onClick={() => check(p)}>
                    Check now
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </TableWrap>
      <PortalForm
        open={editing !== null}
        initial={editing === "new" ? null : editing}
        categories={categories}
        onClose={() => setEditing(null)}
        onSaved={(name) => {
          setMsg({ tone: "ok", text: `Saved ${name}.` });
          reload();
        }}
      />
    </div>
  );
}

function PortalForm({
  open,
  initial,
  categories,
  onClose,
  onSaved,
}: {
  open: boolean;
  initial: AdminPortal | null;
  categories: string[];
  onClose: () => void;
  onSaved: (name: string) => void;
}) {
  const roles = useRoleOptions();
  const [v, setV] = useState<PortalWrite>(EMPTY);
  const [tags, setTags] = useState("");
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (!open) return;
    const base = initial
      ? {
          ...EMPTY,
          ...initial,
          description: initial.description ?? "",
          health_url: initial.health_url ?? "",
          owner_dept: initial.owner_dept ?? "",
          owner_name: initial.owner_name ?? "",
          login: initial.login ?? "own",
          network: initial.network ?? "lan",
          icon: initial.icon ?? "tile",
          tags: initial.tags ?? [],
          how_to_get_access: initial.how_to_get_access ?? "",
          sort_order: initial.sort_order ?? 100,
        }
      : EMPTY;
    setV(base);
    setTags((base.tags ?? []).join(", "));
    setErr(null);
  }, [open, initial]);

  const set = <K extends keyof PortalWrite>(k: K, val: PortalWrite[K]) => setV((s) => ({ ...s, [k]: val }));

  const save = async () => {
    if (!v.code.trim() || !v.name.trim() || !v.category.trim() || !v.url.trim()) return setErr("Code, name, category and URL are required.");
    setBusy(true);
    setErr(null);
    const body: PortalWrite = {
      ...v,
      code: v.code.trim(),
      health_url: v.health_url?.trim() || null,
      tags: tags
        .split(",")
        .map((s) => s.trim())
        .filter(Boolean),
    };
    try {
      if (initial) await admin.updatePortal(initial.id, body);
      else await admin.createPortal(body);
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
      title={initial ? `Edit ${initial.name}` : "Add portal"}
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
        <Field label="Code (unique, kebab-case)" htmlFor="p-code">
          <input id="p-code" className="input" value={v.code} disabled={!!initial} onChange={(e) => set("code", e.target.value.toLowerCase().replace(/[^a-z0-9-]/g, "-"))} />
        </Field>
        <Field label="Name" htmlFor="p-name">
          <input id="p-name" className="input" value={v.name} onChange={(e) => set("name", e.target.value)} />
        </Field>
        <Field label="URL" htmlFor="p-url">
          <input id="p-url" className="input" type="url" value={v.url} onChange={(e) => set("url", e.target.value)} />
        </Field>
        <Field label="Health-check URL (optional; defaults to URL)" htmlFor="p-hurl">
          <input id="p-hurl" className="input" type="url" value={v.health_url ?? ""} onChange={(e) => set("health_url", e.target.value)} />
        </Field>
        <Field label="Category" htmlFor="p-cat">
          <input id="p-cat" className="input" list="p-cats" value={v.category} onChange={(e) => set("category", e.target.value)} />
          <datalist id="p-cats">
            {categories.map((c) => (
              <option key={c} value={c} />
            ))}
          </datalist>
        </Field>
        <Field label="Icon" htmlFor="p-icon">
          <select id="p-icon" className="select" value={v.icon} onChange={(e) => set("icon", e.target.value)}>
            {ICON_NAMES.map((n) => (
              <option key={n}>{n}</option>
            ))}
          </select>
        </Field>
        <Field label="Owner department" htmlFor="p-od">
          <input id="p-od" className="input" value={v.owner_dept} onChange={(e) => set("owner_dept", e.target.value)} />
        </Field>
        <Field label="Owner person" htmlFor="p-on">
          <input id="p-on" className="input" value={v.owner_name} onChange={(e) => set("owner_name", e.target.value)} />
        </Field>
        <Field label="Login" htmlFor="p-login">
          <select id="p-login" className="select" value={v.login} onChange={(e) => set("login", e.target.value)}>
            <option value="own">Own login</option>
            <option value="sso">V2Pulse sign-in (SSO)</option>
            <option value="none">No login</option>
          </select>
        </Field>
        <Field label="Network" htmlFor="p-net">
          <select id="p-net" className="select" value={v.network} onChange={(e) => set("network", e.target.value)}>
            <option value="lan">LAN only</option>
            <option value="internet">Internet</option>
          </select>
        </Field>
        <Field label="Tags (comma separated)" htmlFor="p-tags">
          <input id="p-tags" className="input" value={tags} onChange={(e) => setTags(e.target.value)} />
        </Field>
        <Field label="Sort order" htmlFor="p-sort">
          <input id="p-sort" className="input" type="number" value={v.sort_order} onChange={(e) => set("sort_order", Number(e.target.value))} />
        </Field>
      </div>
      <Field label="Description" htmlFor="p-desc">
        <textarea id="p-desc" className="input" rows={2} value={v.description} onChange={(e) => set("description", e.target.value)} />
      </Field>
      <Field label="How to get access" htmlFor="p-access">
        <textarea id="p-access" className="input" rows={2} value={v.how_to_get_access} onChange={(e) => set("how_to_get_access", e.target.value)} />
      </Field>
      <Field label="Audience roles (none = everyone)">
        <RolePicker roles={roles} value={v.audience_roles} onChange={(r) => set("audience_roles", r)} />
      </Field>
      <label className="inline-flex items-center gap-2 text-[13px]">
        <input type="checkbox" checked={v.is_active} onChange={(e) => set("is_active", e.target.checked)} /> Active (shown in the directory)
      </label>
      {err && (
        <p role="alert" style={{ color: "var(--bad)" }}>
          {err}
        </p>
      )}
    </Modal>
  );
}
