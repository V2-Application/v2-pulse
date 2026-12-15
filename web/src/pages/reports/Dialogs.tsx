import { useQuery } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { library, portals as portalsApi } from "../../api/endpoints";
import type { Folder, FolderItem, ImportNode, ImportPreview } from "../../api/types";
import { Icon, ICON_NAMES } from "../../components/Icon";
import { errText, Field, Modal, RolePicker, Spinner, StatusBadge } from "../../components/ui";
import { useRoleOptions } from "../../lib/roles";
import { folderLabel, isInSubtree, type TreeIndex } from "./treeUtil";

// ---------------------------------------------------------------------------- folder form

export interface FolderFormValue {
  name: string;
  name_hi: string;
  description: string;
  icon: string;
  audience_roles: string[];
}

export function FolderDialog({
  open,
  onClose,
  initial,
  title,
  onSave,
}: {
  open: boolean;
  onClose: () => void;
  initial?: Partial<Folder>;
  title: string;
  onSave: (v: FolderFormValue) => Promise<void>;
}) {
  const roles = useRoleOptions();
  const [v, setV] = useState<FolderFormValue>({ name: "", name_hi: "", description: "", icon: "folder", audience_roles: [] });
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    if (open) {
      setV({
        name: initial?.name ?? "",
        name_hi: initial?.name_hi ?? "",
        description: initial?.description ?? "",
        icon: initial?.icon ?? "folder",
        audience_roles: initial?.audience_roles ?? [],
      });
      setErr(null);
    }
  }, [open, initial]);

  const save = async () => {
    if (!v.name.trim()) return setErr("Name is required.");
    setBusy(true);
    setErr(null);
    try {
      await onSave({ ...v, name: v.name.trim(), name_hi: v.name_hi.trim() });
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
      title={title}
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
      <Field label="Name (English)" htmlFor="f-name">
        <input id="f-name" className="input" value={v.name} onChange={(e) => setV({ ...v, name: e.target.value })} />
      </Field>
      <Field label="Name (Hindi, optional)" htmlFor="f-namehi">
        <input id="f-namehi" className="input" lang="hi" value={v.name_hi} onChange={(e) => setV({ ...v, name_hi: e.target.value })} />
      </Field>
      <Field label="Description" htmlFor="f-desc">
        <textarea id="f-desc" className="input" rows={2} value={v.description} onChange={(e) => setV({ ...v, description: e.target.value })} />
      </Field>
      <Field label="Icon" htmlFor="f-icon">
        <select id="f-icon" className="select" value={v.icon} onChange={(e) => setV({ ...v, icon: e.target.value })}>
          {ICON_NAMES.map((n) => (
            <option key={n} value={n}>
              {n}
            </option>
          ))}
        </select>
      </Field>
      <Field label="Who can see this folder (none selected = everyone who can see the parent)">
        <RolePicker roles={roles} value={v.audience_roles} onChange={(r) => setV({ ...v, audience_roles: r })} />
      </Field>
      {err && (
        <p role="alert" style={{ color: "var(--bad)" }}>
          {err}
        </p>
      )}
    </Modal>
  );
}

// ---------------------------------------------------------------------------- move (keyboard alternative to drag-drop)

export function MoveDialog({
  open,
  onClose,
  folder,
  idx,
  lang,
  onMove,
}: {
  open: boolean;
  onClose: () => void;
  folder: Folder | null;
  idx: TreeIndex;
  lang: string;
  onMove: (parentId: string | null) => Promise<void>;
}) {
  const [target, setTarget] = useState<string>("");
  const [err, setErr] = useState<string | null>(null);
  useEffect(() => {
    if (open) {
      setTarget(folder?.parent_id ?? "");
      setErr(null);
    }
  }, [open, folder]);
  if (!folder) return null;

  const options: { id: string; label: string; disabled: boolean }[] = [];
  const walk = (parent: string | null, depth: number) => {
    for (const f of idx.children.get(parent) ?? []) {
      options.push({ id: f.id, label: `${"  ".repeat(depth)}${depth ? "└ " : ""}${folderLabel(f, lang)}`, disabled: isInSubtree(idx, folder.id, f.id) });
      walk(f.id, depth + 1);
    }
  };
  walk(null, 0);

  const go = async () => {
    try {
      await onMove(target || null);
      onClose();
    } catch (e) {
      setErr(errText(e));
    }
  };

  return (
    <Modal
      open={open}
      onClose={onClose}
      title={`Move "${folderLabel(folder, lang)}" to…`}
      footer={
        <>
          <button className="btn" onClick={onClose}>
            Cancel
          </button>
          <button className="btn btn-primary" onClick={go}>
            Move
          </button>
        </>
      }
    >
      <Field label="New parent folder" htmlFor="mv-target">
        <select id="mv-target" className="select" size={12} style={{ height: "auto", whiteSpace: "pre" }} value={target} onChange={(e) => setTarget(e.target.value)}>
          <option value="">(Top level of this tree)</option>
          {options.map((o) => (
            <option key={o.id} value={o.id} disabled={o.disabled}>
              {o.label}
              {o.disabled ? " (itself or inside it)" : ""}
            </option>
          ))}
        </select>
      </Field>
      {err && (
        <p role="alert" style={{ color: "var(--bad)" }}>
          {err}
        </p>
      )}
    </Modal>
  );
}

// ---------------------------------------------------------------------------- move a report to another folder

export function ItemMoveDialog({
  open,
  onClose,
  item,
  idx,
  lang,
  onMove,
}: {
  open: boolean;
  onClose: () => void;
  item: FolderItem | null;
  idx: TreeIndex;
  lang: string;
  onMove: (folderId: string) => Promise<void>;
}) {
  const [target, setTarget] = useState<string>("");
  const [err, setErr] = useState<string | null>(null);
  useEffect(() => {
    if (open) {
      setTarget("");
      setErr(null);
    }
  }, [open, item]);
  if (!item) return null;

  const options: { id: string; label: string; current: boolean }[] = [];
  const walk = (parent: string | null, depth: number) => {
    for (const f of idx.children.get(parent) ?? []) {
      options.push({ id: f.id, label: `${"  ".repeat(depth)}${depth ? "└ " : ""}${folderLabel(f, lang)}`, current: f.id === item.folder_id });
      walk(f.id, depth + 1);
    }
  };
  walk(null, 0);

  const go = async () => {
    if (!target) return;
    try {
      await onMove(target);
      onClose();
    } catch (e) {
      setErr(errText(e));
    }
  };

  return (
    <Modal
      open={open}
      onClose={onClose}
      title={`Move "${item.title}" to…`}
      footer={
        <>
          <button className="btn" onClick={onClose}>
            Cancel
          </button>
          <button className="btn btn-primary" onClick={go} disabled={!target}>
            Move
          </button>
        </>
      }
    >
      <Field label="Folder" htmlFor="imv-target">
        <select id="imv-target" className="select" size={14} style={{ height: "auto", whiteSpace: "pre" }} value={target} onChange={(e) => setTarget(e.target.value)}>
          {options.map((o) => (
            <option key={o.id} value={o.id} disabled={o.current}>
              {o.label}
              {o.current ? " (current)" : ""}
            </option>
          ))}
        </select>
      </Field>
      {err && (
        <p role="alert" style={{ color: "var(--bad)" }}>
          {err}
        </p>
      )}
    </Modal>
  );
}

// ---------------------------------------------------------------------------- add item

type AddKind = "report" | "portal" | "link";

export function AddItemDialog({
  open,
  onClose,
  onAdd,
}: {
  open: boolean;
  onClose: () => void;
  onAdd: (b: { kind: AddKind; report_code?: string; portal_id?: string; url?: string; title?: string }) => Promise<void>;
}) {
  const [kind, setKind] = useState<AddKind>("report");
  const [q, setQ] = useState("");
  const [title, setTitle] = useState("");
  const [url, setUrl] = useState("");
  const [err, setErr] = useState<string | null>(null);
  useEffect(() => {
    if (open) {
      setQ("");
      setTitle("");
      setUrl("");
      setErr(null);
    }
  }, [open]);

  const reports = useQuery({ queryKey: ["catalog-pick", q], queryFn: () => library.catalog({ q }), enabled: open && kind === "report" });
  const ports = useQuery({ queryKey: ["portals"], queryFn: portalsApi.list, enabled: open && kind === "portal" });

  const add = async (b: Parameters<typeof onAdd>[0]) => {
    setErr(null);
    try {
      await onAdd(b);
      onClose();
    } catch (e) {
      setErr(errText(e));
    }
  };

  const s = q.trim().toLowerCase();
  return (
    <Modal open={open} onClose={onClose} title="Add to folder">
      <div className="flex gap-2 mb-3" role="group" aria-label="Item type">
        {(["report", "portal", "link"] as AddKind[]).map((k) => (
          <button key={k} className="chip" aria-pressed={kind === k} onClick={() => setKind(k)}>
            {k === "report" ? "Report" : k === "portal" ? "Portal" : "Link"}
          </button>
        ))}
      </div>
      {kind !== "link" && (
        <input className="input mb-2" type="search" placeholder={kind === "report" ? "Search the report catalog" : "Search portals"} value={q} onChange={(e) => setQ(e.target.value)} aria-label="Search" />
      )}
      {kind === "report" && (
        <ul className="list-none m-0 p-0 max-h-72 overflow-y-auto">
          {reports.isLoading && <Spinner />}
          {(reports.data?.data ?? []).map((r) => (
            <li key={r.code}>
              <button className="btn w-full justify-start mb-1 text-left" style={{ height: "auto", padding: "6px 10px" }} onClick={() => add({ kind: "report", report_code: r.code })}>
                <Icon name={r.kind === "table" ? "table" : r.kind === "file" ? "file" : r.kind === "control_tower" ? "tower" : "link"} />
                <span className="min-w-0 flex-1">
                  <span className="block font-semibold truncate">{r.name}</span>
                  <span className="block text-xs muted truncate">
                    {r.code} · {r.kind} · {r.layer} · {r.owner_dept}
                  </span>
                </span>
                <StatusBadge value={r.status === "live" ? "OK" : r.status === "deprecated" ? "RETIRED" : "SCHEDULED"} />
              </button>
            </li>
          ))}
        </ul>
      )}
      {kind === "portal" && (
        <ul className="list-none m-0 p-0 max-h-72 overflow-y-auto">
          {(ports.data?.data ?? [])
            .filter((p) => !s || p.name.toLowerCase().includes(s) || p.code.includes(s))
            .map((p) => (
              <li key={p.id}>
                <button className="btn w-full justify-start mb-1" onClick={() => add({ kind: "portal", portal_id: p.id })}>
                  <Icon name={p.icon} /> <span className="truncate">{p.name}</span>
                  <span className="ml-auto text-xs muted">{p.category}</span>
                </button>
              </li>
            ))}
        </ul>
      )}
      {kind === "link" && (
        <>
          <Field label="Title" htmlFor="ln-title">
            <input id="ln-title" className="input" value={title} onChange={(e) => setTitle(e.target.value)} />
          </Field>
          <Field label="URL" htmlFor="ln-url">
            <input id="ln-url" className="input" type="url" placeholder="https://" value={url} onChange={(e) => setUrl(e.target.value)} />
          </Field>
          <button className="btn btn-primary" disabled={!title.trim() || !/^https?:\/\//i.test(url.trim())} onClick={() => add({ kind: "link", title: title.trim(), url: url.trim() })}>
            Add link
          </button>
        </>
      )}
      {err && (
        <p role="alert" className="mt-2" style={{ color: "var(--bad)" }}>
          {err}
        </p>
      )}
    </Modal>
  );
}

// ---------------------------------------------------------------------------- paste design

const HELP = `Indented outline (2 spaces or a tab per level):
Sales
  Daily
    TD-MTD sales | report:RXL_TDMTD
    Store dashboard | https://example/x
  Monthly
Stock
  Ageing | portal:report-portal

Excel paste (columns Level1 ⇥ Level2 ⇥ …; the last cell may be "Title | ref").
Rows give full paths; blank leading cells repeat the row above.

ref = report:<code> | portal:<code> | https://url`;

export function PasteDesignDialog({
  open,
  onClose,
  tree,
  currentFolder,
  lang,
  onApplied,
}: {
  open: boolean;
  onClose: () => void;
  tree: string;
  currentFolder: Folder | null;
  lang: string;
  onApplied: (msg: string) => void;
}) {
  const [text, setText] = useState("");
  const [target, setTarget] = useState<"folder" | "root">("folder");
  const [mode, setMode] = useState<"merge" | "replace">("merge");
  const [preview, setPreview] = useState<ImportPreview | null>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  useEffect(() => {
    if (open) {
      setPreview(null);
      setErr(null);
      setTarget(currentFolder ? "folder" : "root");
    }
  }, [open, currentFolder]);

  const body = () => ({ tree, target_folder_id: target === "folder" && currentFolder ? currentFolder.id : null, mode, text });

  const doPreview = async () => {
    setBusy(true);
    setErr(null);
    try {
      const r = await library.importPreview(body());
      setPreview(r.data);
    } catch (e) {
      setErr(errText(e));
    } finally {
      setBusy(false);
    }
  };

  const apply = async () => {
    setBusy(true);
    setErr(null);
    try {
      const r = await library.importApply(body());
      const c = r.data.counts;
      onApplied(`Design applied: ${c.new_folders} new folders, ${c.items} items.`);
      setText("");
      onClose();
    } catch (e) {
      setErr(errText(e));
    } finally {
      setBusy(false);
    }
  };

  const invalidate = () => setPreview(null);

  return (
    <Modal
      open={open}
      onClose={onClose}
      wide
      title="Paste design"
      footer={
        <>
          <button className="btn" onClick={onClose}>
            Cancel
          </button>
          <button className="btn" onClick={doPreview} disabled={busy || !text.trim()}>
            Preview
          </button>
          <button
            className="btn btn-primary"
            onClick={apply}
            disabled={busy || !preview || preview.counts.errors > 0}
            title={!preview ? "Preview first" : preview.counts.errors > 0 ? "Fix the red lines first" : undefined}
          >
            Apply
          </button>
        </>
      }
    >
      <div className="grid gap-4 md:grid-cols-2">
        <div className="min-w-0">
          <div className="flex flex-wrap gap-3 mb-2 text-[13px]">
            <fieldset className="flex gap-2 items-center border-0 p-0 m-0">
              <legend className="sr-only">Target</legend>
              <label className="flex items-center gap-1">
                <input type="radio" name="tgt" checked={target === "folder"} disabled={!currentFolder} onChange={() => (setTarget("folder"), invalidate())} />
                Into {currentFolder ? `"${folderLabel(currentFolder, lang)}"` : "current folder"}
              </label>
              <label className="flex items-center gap-1">
                <input type="radio" name="tgt" checked={target === "root"} onChange={() => (setTarget("root"), invalidate())} />
                Tree root
              </label>
            </fieldset>
            <fieldset className="flex gap-2 items-center border-0 p-0 m-0">
              <legend className="sr-only">Mode</legend>
              <label className="flex items-center gap-1" title="Add new folders and items; keep what exists">
                <input type="radio" name="mode" checked={mode === "merge"} onChange={() => (setMode("merge"), invalidate())} />
                Merge
              </label>
              <label className="flex items-center gap-1" title="Archive what is under the target, then build exactly this design">
                <input type="radio" name="mode" checked={mode === "replace"} onChange={() => (setMode("replace"), invalidate())} />
                Replace
              </label>
            </fieldset>
          </div>
          <label className="label" htmlFor="paste-text">
            Design
          </label>
          <textarea
            id="paste-text"
            className="input"
            rows={16}
            spellCheck={false}
            style={{ fontFamily: "ui-monospace, Consolas, monospace", fontSize: 13, whiteSpace: "pre", tabSize: 2 }}
            value={text}
            onChange={(e) => (setText(e.target.value), invalidate())}
            onKeyDown={(e) => {
              // Let Tab insert a tab (needed for outlines); Shift+Tab still leaves the field.
              if (e.key === "Tab" && !e.shiftKey) {
                e.preventDefault();
                const el = e.currentTarget;
                const s = el.selectionStart;
                const v = el.value.slice(0, s) + "\t" + el.value.slice(el.selectionEnd);
                setText(v);
                invalidate();
                requestAnimationFrame(() => (el.selectionStart = el.selectionEnd = s + 1));
              }
            }}
            placeholder={HELP}
          />
          {mode === "replace" && (
            <p className="text-xs mt-1" style={{ color: "var(--warn)" }}>
              Replace archives every folder and item under the target first. Archived folders can be restored by an admin.
            </p>
          )}
          <details className="mt-2 text-[13px]">
            <summary className="cursor-pointer">Formats</summary>
            <pre className="text-xs p-2 rounded-md overflow-x-auto" style={{ background: "var(--surface-2)" }}>
              {HELP}
            </pre>
          </details>
        </div>
        <div className="min-w-0">
          <div className="label">Preview</div>
          {busy && <Spinner />}
          {!preview && !busy && <p className="muted text-[13px]">Press Preview to check the design before applying it.</p>}
          {preview && (
            <>
              <p className="text-[13px] m-0 mb-2">
                <span style={{ color: "var(--ok)" }}>{preview.counts.new_folders} new</span> · <span className="muted">{preview.counts.existing_folders} existing</span> ·{" "}
                <span style={{ color: "var(--info)" }}>{preview.counts.items} items</span> ·{" "}
                <span style={{ color: preview.counts.errors ? "var(--bad)" : "var(--text-3)" }}>{preview.counts.errors} errors</span>
              </p>
              <div className="card p-2 max-h-96 overflow-auto text-[13px]">
                <ul className="list-none m-0 p-0">{preview.nodes.map((n, i) => <PreviewNode key={i} n={n} />)}</ul>
              </div>
            </>
          )}
          {err && (
            <p role="alert" style={{ color: "var(--bad)" }}>
              {err}
            </p>
          )}
        </div>
      </div>
    </Modal>
  );
}

function PreviewNode({ n }: { n: ImportNode }) {
  const color = n.status === "error" ? "var(--bad)" : n.type === "item" ? "var(--info)" : n.status === "new" ? "var(--ok)" : "var(--text-3)";
  const tag = n.status === "error" ? "error" : n.type === "item" ? "item" : n.status;
  return (
    <li>
      <div className="flex items-start gap-1.5 py-0.5" style={{ color }}>
        <Icon name={n.type === "item" ? "file" : "folder"} size={15} />
        <span className="min-w-0">
          <span className={n.status === "new" ? "font-semibold" : undefined}>{n.name}</span>
          {n.ref && <span className="text-xs"> → {n.ref}</span>}
          <span className="text-xs"> ({tag}, line {n.line})</span>
          {n.message && <span className="block text-xs">{n.message}</span>}
        </span>
      </div>
      {n.children.length > 0 && (
        <ul className="list-none m-0 pl-4" style={{ borderLeft: "1px solid var(--border)", marginLeft: 7 }}>
          {n.children.map((c, i) => (
            <PreviewNode key={i} n={c} />
          ))}
        </ul>
      )}
    </li>
  );
}
