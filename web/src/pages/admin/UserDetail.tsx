import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { admin, logs, unwrap } from "../../api/endpoints";
import type { OrgNode, Role } from "../../api/types";
import { ActivityList, mergeActivity } from "../../components/Activity";
import { Icon } from "../../components/Icon";
import { Badge, Card, ErrorState, errText, Field, Spinner } from "../../components/ui";
import { fmtAgo, fmtDate, fmtDateTime } from "../../lib/format";
import { useCan } from "../../lib/session";

export default function UserDetail() {
  const { id = "" } = useParams();
  const can = useCan();
  const manage = can("admin.users.manage");
  const qc = useQueryClient();
  const q = useQuery({ queryKey: ["admin-user", id], queryFn: () => admin.user(id) });
  const roles = useQuery({ queryKey: ["admin-roles"], queryFn: admin.roles });
  const [msg, setMsg] = useState<{ tone: "ok" | "bad"; text: string } | null>(null);

  const reload = () => qc.invalidateQueries({ queryKey: ["admin-user", id] });
  const act = async (fn: () => Promise<unknown>, ok: string) => {
    setMsg(null);
    try {
      await fn();
      setMsg({ tone: "ok", text: ok });
      await reload();
    } catch (e) {
      setMsg({ tone: "bad", text: errText(e) });
    }
  };

  if (q.isLoading) return <Spinner />;
  if (q.isError || !q.data) return <ErrorState error={q.error} onRetry={() => q.refetch()} />;
  const u = q.data;
  const roleList = roles.data ? (unwrap<Role[]>(roles.data).data as Role[]) : [];

  return (
    <div className="flex flex-col gap-4">
      <div>
        <Link to="/admin/users" className="text-[13px]">
          ← All users
        </Link>
        <h2 className="text-lg font-semibold m-0 mt-1">
          {u.display_name} <span className="muted font-normal">· {u.emp_code}</span>
        </h2>
        <p className="muted m-0">
          {[u.designation, u.department, u.location_code].filter(Boolean).join(" · ")}
          {" · "}
          <Badge tone={u.status === "active" ? "ok" : "muted"}>{u.status}</Badge>
        </p>
      </div>

      {msg && (
        <div className="card p-3" role={msg.tone === "bad" ? "alert" : "status"} style={{ background: msg.tone === "bad" ? "var(--bad-soft)" : "var(--ok-soft)" }}>
          {msg.text}
        </div>
      )}

      <div className="grid gap-4 lg:grid-cols-2">
        <Card title="Roles">
          <ul className="list-none m-0 p-0 mb-3">
            {u.role_grants.length === 0 && <li className="muted">No roles.</li>}
            {u.role_grants.map((g) => (
              <li key={g.role_code} className="flex items-center gap-2 py-1.5" style={{ borderBottom: "1px solid var(--border)" }}>
                <span className="font-semibold">{g.role_code}</span>
                <Badge tone={g.source === "rule" ? "muted" : "info"}>{g.source === "rule" ? "from HR rule" : "manual"}</Badge>
                {g.valid_to && <span className="text-xs muted">until {fmtDate(g.valid_to)}</span>}
                {manage && g.source !== "rule" && (
                  <button className="btn btn-sm btn-danger ml-auto" aria-label={`Remove role ${g.role_code}`} onClick={() => act(() => admin.removeRole(id, g.role_code), `Removed ${g.role_code}.`)}>
                    <Icon name="x" size={14} />
                  </button>
                )}
              </li>
            ))}
          </ul>
          {manage && <AddRole roles={roleList} existing={u.role_grants.map((g) => g.role_code)} onAdd={(b) => act(() => admin.addRole(id, b), `Granted ${b.role_code}.`)} />}
        </Card>

        <Card title="Scope">
          <ul className="list-none m-0 p-0 mb-3">
            {u.scope_grants.length === 0 && <li className="muted">Home scope only.</li>}
            {u.scope_grants.map((g, i) => {
              const gid = g.grant_id ?? g.id ?? "";
              return (
                <li key={gid || i} className="flex items-center gap-2 py-1.5" style={{ borderBottom: "1px solid var(--border)" }}>
                  <span>
                    <span className="text-xs muted">{g.node.type}</span> <span className="font-semibold">{g.node.name}</span> <span className="text-xs muted">{g.node.code}</span>
                  </span>
                  <Badge tone={g.source === "manual" ? "info" : "muted"}>{g.source}</Badge>
                  {g.valid_to && <span className="text-xs muted">until {fmtDate(g.valid_to)}</span>}
                  {manage && g.source === "manual" && gid && (
                    <button className="btn btn-sm btn-danger ml-auto" aria-label={`Remove scope ${g.node.name}`} onClick={() => act(() => admin.removeScope(id, gid), "Scope removed.")}>
                      <Icon name="x" size={14} />
                    </button>
                  )}
                </li>
              );
            })}
          </ul>
          {manage && <AddScope onAdd={(b) => act(() => admin.addScope(id, b), "Scope granted.")} />}
        </Card>

        <Card title="Sign-in">
          <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-1 text-[13px] m-0 mb-3">
            <dt className="muted">Email (Entra)</dt>
            <dd className="m-0 break-all">{u.email || "— not linked"}</dd>
            <dt className="muted">Local password</dt>
            <dd className="m-0">{u.has_local_password ? "Set" : "Not set"}</dd>
            <dt className="muted">Last sign-in</dt>
            <dd className="m-0">{u.last_login_at ? `${fmtDateTime(u.last_login_at)} (${fmtAgo(u.last_login_at)})` : "Never"}</dd>
          </dl>
          {manage && <SignInForms email={u.email ?? ""} onEmail={(e) => act(() => admin.setEmail(id, e), "Email linked.")} onPassword={(p) => act(() => admin.setPassword(id, p), "Password set. Share it with the user securely.")} />}
          {manage && (
            <button
              className="btn btn-sm btn-danger mt-3"
              onClick={() => {
                if (window.confirm(`Sign ${u.display_name} out of every device?`)) void act(() => admin.revokeSessions(id), "All sessions signed out.");
              }}
            >
              <Icon name="logout" size={14} /> Sign out everywhere
            </button>
          )}
          {u.sessions && u.sessions.length > 0 && (
            <>
              <div className="label mt-3">Active sessions</div>
              <ul className="list-none m-0 p-0 text-xs">
                {u.sessions.map((s, i) => (
                  <li key={s.id ?? i} className="py-1">
                    {s.provider ?? "session"} · {s.ip ?? "?"} · last seen {fmtAgo(s.last_seen_at)}
                  </li>
                ))}
              </ul>
            </>
          )}
        </Card>
      </div>

      {u.effective && (
        <Card title="Effective access">
          <p className="muted mt-0 text-[13px]">What this person can do right now, after HR rules, manual grants and expiry dates.</p>
          <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-2 text-[13px] m-0">
            <dt className="muted">Scope</dt>
            <dd className="m-0">{u.effective.scope_label}</dd>
            <dt className="muted">Departments</dt>
            <dd className="m-0">{u.effective.departments.join(", ") || "—"}</dd>
            <dt className="muted">Roles</dt>
            <dd className="m-0">{u.effective.roles.join(", ") || "—"}</dd>
            <dt className="muted">Permissions</dt>
            <dd className="m-0 flex flex-wrap gap-1">
              {u.effective.permissions.map((p) => (
                <code key={p} className="text-xs px-1.5 rounded" style={{ background: "var(--surface-2)" }}>
                  {p}
                </code>
              ))}
            </dd>
          </dl>
        </Card>
      )}

      {can("admin.audit.view") && <UserActivity empCode={u.emp_code} />}
    </div>
  );
}

function AddRole({ roles, existing, onAdd }: { roles: Role[]; existing: string[]; onAdd: (b: { role_code: string; valid_to?: string | null; reason: string }) => void }) {
  const [role, setRole] = useState("");
  const [until, setUntil] = useState("");
  const [reason, setReason] = useState("");
  return (
    <form
      className="grid gap-2"
      style={{ gridTemplateColumns: "repeat(auto-fit, minmax(min(100%, 140px), 1fr))" }}
      onSubmit={(e) => {
        e.preventDefault();
        onAdd({ role_code: role, valid_to: until || null, reason });
        setRole("");
        setReason("");
        setUntil("");
      }}
    >
      <select className="select" aria-label="Role" value={role} onChange={(e) => setRole(e.target.value)}>
        <option value="">Add role…</option>
        {roles
          .filter((r) => !existing.includes(r.code))
          .map((r) => (
            <option key={r.code} value={r.code}>
              {r.code} — {r.name}
            </option>
          ))}
      </select>
      <input className="input" type="date" aria-label="Valid until (optional)" title="Valid until (optional)" value={until} onChange={(e) => setUntil(e.target.value)} />
      <input className="input" placeholder="Reason (required)" aria-label="Reason" value={reason} onChange={(e) => setReason(e.target.value)} />
      <button className="btn btn-primary" disabled={!role || !reason.trim()}>
        Grant
      </button>
    </form>
  );
}

function AddScope({ onAdd }: { onAdd: (b: { node_id: string; valid_to?: string | null; reason: string }) => void }) {
  const [type, setType] = useState("");
  const [q, setQ] = useState("");
  const [node, setNode] = useState<OrgNode | null>(null);
  const [until, setUntil] = useState("");
  const [reason, setReason] = useState("");
  const nodes = useQuery({ queryKey: ["nodes", type, q], queryFn: () => admin.nodes({ type, q }), enabled: q.trim().length >= 1 || !!type });
  const list = nodes.data ? (unwrap<OrgNode[]>(nodes.data).data as OrgNode[]) : [];

  return (
    <div>
      <div className="grid gap-2 mb-2" style={{ gridTemplateColumns: "140px 1fr" }}>
        <select className="select" aria-label="Node type" value={type} onChange={(e) => setType(e.target.value)}>
          <option value="">Any type</option>
          {["zone", "region", "cluster", "store", "site", "dept"].map((t) => (
            <option key={t}>{t}</option>
          ))}
        </select>
        <input className="input" type="search" placeholder="Find zone, region, cluster, store, site or department" aria-label="Find node" value={q} onChange={(e) => setQ(e.target.value)} />
      </div>
      {list.length > 0 && !node && (
        <ul className="list-none m-0 p-0 max-h-48 overflow-y-auto card mb-2">
          {list.slice(0, 50).map((n) => (
            <li key={n.id}>
              <button className="w-full text-left px-3 py-2" style={{ background: "none", border: 0, cursor: "pointer", color: "var(--text)" }} onClick={() => setNode(n)}>
                <span className="text-xs muted">{n.type}</span> <span className="font-semibold">{n.name}</span> <span className="text-xs muted">{n.code}</span>
              </button>
            </li>
          ))}
        </ul>
      )}
      {node && (
        <form
          className="grid gap-2"
          style={{ gridTemplateColumns: "repeat(auto-fit, minmax(min(100%, 140px), 1fr))" }}
          onSubmit={(e) => {
            e.preventDefault();
            onAdd({ node_id: node.id, valid_to: until || null, reason });
            setNode(null);
            setQ("");
            setReason("");
            setUntil("");
          }}
        >
          <span className="chip" style={{ cursor: "default" }}>
            {node.type}: {node.name}
            <button type="button" aria-label="Clear" style={{ background: "none", border: 0, cursor: "pointer", color: "inherit" }} onClick={() => setNode(null)}>
              <Icon name="x" size={12} />
            </button>
          </span>
          <input className="input" type="date" aria-label="Valid until (optional)" value={until} onChange={(e) => setUntil(e.target.value)} />
          <input className="input" placeholder="Reason (required)" aria-label="Reason" value={reason} onChange={(e) => setReason(e.target.value)} />
          <button className="btn btn-primary" disabled={!reason.trim()}>
            Grant scope
          </button>
        </form>
      )}
    </div>
  );
}

function SignInForms({ email, onEmail, onPassword }: { email: string; onEmail: (e: string) => void; onPassword: (p: string) => void }) {
  const [e, setE] = useState(email);
  const [p, setP] = useState("");
  return (
    <div className="grid gap-3">
      <form
        onSubmit={(ev) => {
          ev.preventDefault();
          onEmail(e.trim());
        }}
      >
        <Field label="Link Microsoft sign-in email" htmlFor="u-email">
          <div className="flex gap-2">
            <input id="u-email" className="input" type="email" value={e} onChange={(ev) => setE(ev.target.value)} />
            <button className="btn" disabled={!e.includes("@")}>
              Save
            </button>
          </div>
        </Field>
      </form>
      <form
        onSubmit={(ev) => {
          ev.preventDefault();
          onPassword(p);
          setP("");
        }}
      >
        <Field label="Set break-glass password (min 10 characters)" htmlFor="u-pw">
          <div className="flex gap-2">
            <input id="u-pw" className="input" type="password" autoComplete="new-password" value={p} onChange={(ev) => setP(ev.target.value)} />
            <button className="btn" disabled={p.length < 10}>
              Set
            </button>
          </div>
        </Field>
      </form>
    </div>
  );
}

function UserActivity({ empCode }: { empCode: string }) {
  const a = useQuery({ queryKey: ["user-actions", empCode], queryFn: () => logs.actions({ actor: empCode, limit: 50 }) });
  const v = useQuery({ queryKey: ["user-access", empCode], queryFn: () => logs.access({ actor: empCode, limit: 50 }) });
  return (
    <Card
      title="Activity"
      actions={
        <Link className="text-[13px]" to={`/admin/logs?actor=${encodeURIComponent(empCode)}`}>
          Open in Logs
        </Link>
      }
    >
      {(a.isLoading || v.isLoading) && <Spinner />}
      {(a.isError || v.isError) && <ErrorState error={a.error ?? v.error} />}
      {a.data && v.data && <ActivityList rows={mergeActivity(a.data.data, v.data.data).slice(0, 50)} />}
    </Card>
  );
}
