import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useMemo, useState, type DragEvent } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { library } from "../../api/endpoints";
import type { Folder, FolderItem } from "../../api/types";
import { Icon } from "../../components/Icon";
import { Empty, ErrorState, errText, PageHeader, PortalStatusBadge, Spinner } from "../../components/ui";
import { useI18n } from "../../i18n";
import { openPortal } from "../../lib/portal";
import { AddItemDialog, FolderDialog, ItemMoveDialog, MoveDialog, PasteDesignDialog } from "./Dialogs";
import { folderLabel, indexTree, isInSubtree, pathTo, treeLabel, type TreeIndex } from "./treeUtil";

const KIND_ICON: Record<string, string> = { table: "table", file: "file", link: "link", portal: "grid", control_tower: "tower" };

export default function LibraryBrowser() {
  const { lang } = useI18n();
  const [params, setParams] = useSearchParams();
  const navigate = useNavigate();
  const qc = useQueryClient();

  const trees = useQuery({ queryKey: ["lib-trees"], queryFn: library.trees });
  const treeList = trees.data?.data ?? [];
  const treeKey = params.get("tree") || treeList[0]?.tree || "";
  const folderId = params.get("folder");

  const tq = useQuery({ queryKey: ["lib-tree", treeKey], queryFn: () => library.tree(treeKey), enabled: !!treeKey });
  const tree = tq.data?.data;
  const idx = useMemo(() => indexTree(tree), [tree]);
  const canEdit = !!tree?.can_edit;

  const [edit, setEdit] = useState(false);
  const [expanded, setExpanded] = useState<Set<string>>(new Set());
  const [search, setSearch] = useState("");
  const [msg, setMsg] = useState<{ tone: "ok" | "bad"; text: string } | null>(null);
  const [dlg, setDlg] = useState<null | { type: "new" | "edit" | "move" | "add" | "paste"; folder?: Folder | null }>(null);
  const [moveItem, setMoveItem] = useState<FolderItem | null>(null);

  const current = folderId ? idx.byId.get(folderId) ?? null : null;
  const crumbs = pathTo(idx, folderId);

  // Keep the path to the open folder expanded.
  useEffect(() => {
    if (crumbs.length) setExpanded((s) => new Set([...s, ...crumbs.map((c) => c.id)]));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [folderId, tree]);

  useEffect(() => {
    if (!canEdit) setEdit(false);
  }, [canEdit]);

  const go = (tr: string, folder: string | null) => {
    const p = new URLSearchParams();
    p.set("tree", tr);
    if (folder) p.set("folder", folder);
    setParams(p);
  };

  const refresh = () => qc.invalidateQueries({ queryKey: ["lib-tree", treeKey] });
  const act = async (fn: () => Promise<unknown>, ok?: string) => {
    setMsg(null);
    try {
      await fn();
      if (ok) setMsg({ tone: "ok", text: ok });
      await refresh();
    } catch (e) {
      setMsg({ tone: "bad", text: errText(e) });
    }
  };

  const subfolders = idx.children.get(folderId ?? null) ?? [];
  const items = folderId ? idx.items.get(folderId) ?? [] : [];

  const moveFolder = (f: Folder, parent: string | null, pos?: number) => {
    if (isInSubtree(idx, f.id, parent)) return setMsg({ tone: "bad", text: "A folder cannot move inside itself." });
    const pos2 = pos ?? (idx.children.get(parent) ?? []).filter((x) => x.id !== f.id).length;
    return act(() => library.moveFolder(f.id, parent, pos2), `Moved "${f.name}".`);
  };

  const reorderFolder = (f: Folder, delta: number) => {
    const sibs = idx.children.get(f.parent_id ?? null) ?? [];
    const i = sibs.findIndex((x) => x.id === f.id);
    const j = i + delta;
    if (j < 0 || j >= sibs.length) return;
    return act(() => library.moveFolder(f.id, f.parent_id ?? null, j));
  };

  const reorderItem = (it: FolderItem, delta: number) => {
    const i = items.findIndex((x) => x.id === it.id);
    const j = i + delta;
    if (j < 0 || j >= items.length) return;
    return act(() => library.updateItem(it.id, { sort_order: j }));
  };

  const openItem = (it: FolderItem) => {
    if (it.kind === "report" && it.report) navigate(`/reports/view/${encodeURIComponent(it.report.code)}`);
    else if (it.kind === "portal" && it.portal) void openPortal({ ...it.portal, category: "", status: it.portal.status });
    // 09-Dec-2026: a link to a V2Pulse page ("/reports/dynamic/...", e.g. B&M > T&A gap reports) opens in this tab
    // only the app's own pages go through the router; pages the server serves itself (/retail-ops-dashboard, /rxl, /mis/...)
    // load normally in this tab - the router does not know them and fell back to Home
    else if (it.url && /^\/(reports|masters)\//i.test(it.url)) navigate(it.url);
    else if (it.url && /^\/(?![\/\\])/.test(it.url) && !/^\/(api|assets)\//i.test(it.url)) window.location.assign(it.url);
    else if (it.url) window.open(it.url, "_blank", "noopener");
  };

  return (
    <div>
      <PageHeader
        title="Report library"
        subtitle="Central and department reports, organised in folders."
        actions={
          <div className="relative w-full sm:w-72">
            <span className="absolute left-3 top-1/2 -translate-y-1/2 muted" aria-hidden="true">
              <Icon name="search" />
            </span>
            <input className="input" style={{ paddingLeft: 36 }} type="search" placeholder="Search the library" aria-label="Search the library" value={search} onChange={(e) => setSearch(e.target.value)} />
          </div>
        }
      />

      {/* Tree switcher */}
      <div className="flex flex-wrap gap-2 mb-4" role="group" aria-label="Library">
        {trees.isLoading && <Spinner />}
        {treeList.map((t) => (
          <button key={t.tree} className="chip" aria-pressed={t.tree === treeKey} onClick={() => go(t.tree, null)}>
            <Icon name={t.tree === "central" ? "shield" : "people"} size={14} />
            {t.name || treeLabel(t.tree)}
          </button>
        ))}
      </div>

      {msg && (
        <div className="card p-3 mb-3 flex items-center gap-2" role={msg.tone === "bad" ? "alert" : "status"} style={{ background: msg.tone === "bad" ? "var(--bad-soft)" : "var(--ok-soft)" }}>
          <span className="flex-1">{msg.text}</span>
          <button className="btn btn-sm" onClick={() => setMsg(null)} aria-label="Dismiss">
            <Icon name="x" />
          </button>
        </div>
      )}

      {search.trim().length >= 2 ? (
        <SearchResults q={search.trim()} onPick={(tr, f) => (setSearch(""), go(tr, f))} />
      ) : (
        <>
          {trees.isError && <ErrorState error={trees.error} onRetry={() => trees.refetch()} />}
          {tq.isError && <ErrorState error={tq.error} onRetry={() => tq.refetch()} />}
          {tq.isLoading && <Spinner />}
          {tree && (
            <div className="grid gap-4 md:grid-cols-[280px_1fr]">
              {/* Folder tree (desktop) */}
              <aside className="hidden md:block card p-2 self-start sticky top-20 max-h-[calc(100vh-7rem)] overflow-auto" aria-label="Folders">
                <div className="flex items-center justify-between gap-2 px-2 py-1 mb-1">
                  <button className="font-semibold text-left" style={{ background: "none", border: 0, cursor: "pointer", color: "var(--text)" }} onClick={() => go(treeKey, null)}>
                    {treeList.find((t) => t.tree === treeKey)?.name ?? treeLabel(treeKey)}
                  </button>
                  {canEdit && (
                    <button className="btn btn-sm" aria-pressed={edit} onClick={() => setEdit((e) => !e)}>
                      <Icon name="edit" size={14} /> {edit ? "Done" : "Edit"}
                    </button>
                  )}
                </div>
                <RootDrop enabled={edit} onDropFolder={(id) => { const f = idx.byId.get(id); if (f) void moveFolder(f, null); }} />
                <ul role="tree" aria-label="Folders" className="list-none m-0 p-0">
                  {(idx.children.get(null) ?? []).map((f) => (
                    <TreeNode
                      key={f.id}
                      f={f}
                      idx={idx}
                      depth={0}
                      lang={lang}
                      selected={folderId}
                      expanded={expanded}
                      setExpanded={setExpanded}
                      onSelect={(id) => go(treeKey, id)}
                      edit={edit}
                      onDropFolder={(dragId, target) => {
                        const d = idx.byId.get(dragId);
                        if (d) void moveFolder(d, target);
                      }}
                    />
                  ))}
                </ul>
                {(idx.children.get(null) ?? []).length === 0 && <p className="muted text-[13px] px-2">No folders yet.</p>}
              </aside>

              {/* Contents */}
              <section className="min-w-0" aria-label="Folder contents">
                <nav aria-label="Breadcrumb" className="flex flex-wrap items-center gap-1 text-[13px] mb-3">
                  <button className="underline-offset-2" style={{ background: "none", border: 0, color: "var(--brand)", cursor: "pointer", padding: 0 }} onClick={() => go(treeKey, null)}>
                    {treeList.find((t) => t.tree === treeKey)?.name ?? treeLabel(treeKey)}
                  </button>
                  {crumbs.map((c, i) => (
                    <span key={c.id} className="flex items-center gap-1">
                      <Icon name="chevron" size={12} />
                      {i === crumbs.length - 1 ? (
                        <span aria-current="page" className="font-semibold">
                          {folderLabel(c, lang)}
                        </span>
                      ) : (
                        <button style={{ background: "none", border: 0, color: "var(--brand)", cursor: "pointer", padding: 0 }} onClick={() => go(treeKey, c.id)}>
                          {folderLabel(c, lang)}
                        </button>
                      )}
                    </span>
                  ))}
                </nav>

                {current?.description && <p className="muted mt-0">{current.description}</p>}

                {canEdit && (
                  <div className="flex flex-wrap gap-2 mb-3">
                    <button className="btn btn-sm md:hidden" aria-pressed={edit} onClick={() => setEdit((e) => !e)}>
                      <Icon name="edit" size={14} /> {edit ? "Done" : "Edit"}
                    </button>
                    {edit && (
                      <>
                        <button className="btn btn-sm" onClick={() => setDlg({ type: "new" })}>
                          <Icon name="plus" size={14} /> New folder
                        </button>
                        {current && (
                          <>
                            <button className="btn btn-sm" onClick={() => setDlg({ type: "add" })}>
                              <Icon name="plus" size={14} /> Add report / portal / link
                            </button>
                            <button className="btn btn-sm" onClick={() => setDlg({ type: "edit", folder: current })}>
                              <Icon name="edit" size={14} /> Rename / access
                            </button>
                            <button className="btn btn-sm" onClick={() => setDlg({ type: "move", folder: current })}>
                              <Icon name="move" size={14} /> Move to…
                            </button>
                            <button
                              className="btn btn-sm btn-danger"
                              onClick={() => {
                                if (window.confirm(`Archive "${current.name}" and everything inside it?`)) {
                                  void act(() => library.deleteFolder(current.id), `Archived "${current.name}".`).then(() => go(treeKey, current.parent_id ?? null));
                                }
                              }}
                            >
                              <Icon name="trash" size={14} /> Archive
                            </button>
                          </>
                        )}
                        <button className="btn btn-sm" onClick={() => setDlg({ type: "paste" })}>
                          <Icon name="paste" size={14} /> Paste design
                        </button>
                      </>
                    )}
                  </div>
                )}

                {subfolders.length === 0 && items.length === 0 && <Empty>{folderId ? "This folder is empty." : "No folders yet."}</Empty>}

                {subfolders.length > 0 && (
                  <ul className="list-none m-0 p-0 grid gap-2 mb-4" style={{ gridTemplateColumns: "repeat(auto-fill, minmax(min(100%, 240px), 1fr))" }}>
                    {subfolders.map((f, i) => (
                      <li key={f.id} className="card flex items-center gap-2 p-2">
                        <button className="flex items-center gap-3 flex-1 min-w-0 text-left p-1" style={{ background: "none", border: 0, cursor: "pointer", color: "var(--text)", minHeight: 44 }} onClick={() => go(treeKey, f.id)}>
                          <span style={{ color: "var(--brand)" }}>
                            <Icon name={f.icon || "folder"} size={22} />
                          </span>
                          <span className="min-w-0">
                            <span className="block font-semibold truncate">{folderLabel(f, lang)}</span>
                            <span className="block text-xs muted">
                              {(idx.children.get(f.id) ?? []).length} folders · {f.item_count ?? (idx.items.get(f.id) ?? []).length} items
                              {f.audience_roles.length > 0 && ` · ${f.audience_roles.join(", ")}`}
                            </span>
                          </span>
                        </button>
                        {edit && (
                          <span className="flex flex-col">
                            <button className="btn btn-sm" aria-label={`Move ${f.name} up`} disabled={i === 0} onClick={() => reorderFolder(f, -1)}>
                              <Icon name="up" size={12} />
                            </button>
                            <button className="btn btn-sm" aria-label={`Move ${f.name} down`} disabled={i === subfolders.length - 1} onClick={() => reorderFolder(f, 1)}>
                              <Icon name="down" size={12} />
                            </button>
                          </span>
                        )}
                      </li>
                    ))}
                  </ul>
                )}

                {items.length > 0 && (
                  <ul className="list-none m-0 p-0 card">
                    {items.map((it, i) => (
                      <li key={it.id} className="flex items-center gap-3 p-3" style={{ borderBottom: i < items.length - 1 ? "1px solid var(--border)" : undefined }}>
                        <span style={{ color: "var(--brand)" }}>
                          <Icon name={it.kind === "report" ? KIND_ICON[it.report?.kind ?? ""] ?? "file" : it.kind === "portal" ? "grid" : "link"} />
                        </span>
                        <button className="min-w-0 flex-1 text-left" style={{ background: "none", border: 0, cursor: "pointer", color: "var(--text)", padding: 0, minHeight: 36 }} onClick={() => openItem(it)}>
                          <span className="block font-semibold">{it.title}</span>
                          <span className="block text-xs muted truncate">
                            {it.kind === "report" && it.report
                              ? `${it.report.code} · ${it.report.kind}${it.report.owner_dept ? ` · ${it.report.owner_dept}` : ""}${it.report.status !== "live" ? ` · ${it.report.status}` : ""}`
                              : it.kind === "portal" && it.portal
                                ? `Portal · ${it.portal.url}`
                                : it.url}
                          </span>
                        </button>
                        {it.kind === "portal" && it.portal && <PortalStatusBadge value={it.portal.status} />}
                        {it.kind !== "report" && <Icon name="external" size={14} />}
                        {edit && (
                          <span className="flex gap-1">
                            <button className="btn btn-sm" aria-label={`Move ${it.title} up`} disabled={i === 0} onClick={() => reorderItem(it, -1)}>
                              <Icon name="up" size={12} />
                            </button>
                            <button className="btn btn-sm" aria-label={`Move ${it.title} down`} disabled={i === items.length - 1} onClick={() => reorderItem(it, 1)}>
                              <Icon name="down" size={12} />
                            </button>
                            <button className="btn btn-sm" aria-label={`Move ${it.title} to another folder`} title="Move to another folder" onClick={() => setMoveItem(it)}>
                              Move
                            </button>
                            <button className="btn btn-sm btn-danger" aria-label={`Remove ${it.title}`} onClick={() => act(() => library.deleteItem(it.id), `Removed "${it.title}".`)}>
                              <Icon name="trash" size={12} />
                            </button>
                          </span>
                        )}
                      </li>
                    ))}
                  </ul>
                )}

                {!folderId && (
                  <p className="text-xs muted mt-4">
                    Looking for a report that is not filed yet? Admins manage the catalog in <Link to="/admin/reports">Admin › Reports catalog</Link>.
                  </p>
                )}
              </section>
            </div>
          )}
        </>
      )}

      <FolderDialog
        open={dlg?.type === "new"}
        onClose={() => setDlg(null)}
        title={current ? `New folder in "${folderLabel(current, lang)}"` : "New top-level folder"}
        onSave={async (v) => {
          const f = await library.createFolder({ tree: treeKey, parent_id: folderId, ...v });
          setMsg({ tone: "ok", text: `Created "${v.name}".` });
          await refresh();
          if (f?.id) setExpanded((s) => new Set([...s, folderId ?? "", f.id]));
        }}
      />
      <FolderDialog
        open={dlg?.type === "edit"}
        onClose={() => setDlg(null)}
        title="Rename / access"
        initial={dlg?.folder ?? undefined}
        onSave={async (v) => {
          await library.updateFolder(dlg!.folder!.id, v);
          setMsg({ tone: "ok", text: "Saved." });
          await refresh();
        }}
      />
      <MoveDialog
        open={dlg?.type === "move"}
        onClose={() => setDlg(null)}
        folder={dlg?.folder ?? null}
        idx={idx}
        lang={lang}
        onMove={async (parent) => {
          const f = dlg!.folder!;
          await library.moveFolder(f.id, parent, (idx.children.get(parent) ?? []).filter((x) => x.id !== f.id).length);
          setMsg({ tone: "ok", text: `Moved "${f.name}".` });
          await refresh();
        }}
      />
      <ItemMoveDialog
        open={!!moveItem}
        onClose={() => setMoveItem(null)}
        item={moveItem}
        idx={idx}
        lang={lang}
        onMove={async (target) => {
          const it = moveItem!;
          await library.updateItem(it.id, { folder_id: target });
          setMsg({ tone: "ok", text: `Moved "${it.title}".` });
          await refresh();
        }}
      />
      <AddItemDialog
        open={dlg?.type === "add"}
        onClose={() => setDlg(null)}
        onAdd={async (b) => {
          await library.addItem(folderId!, b);
          setMsg({ tone: "ok", text: "Added." });
          await refresh();
        }}
      />
      <PasteDesignDialog
        open={dlg?.type === "paste"}
        onClose={() => setDlg(null)}
        tree={treeKey}
        currentFolder={current}
        lang={lang}
        onApplied={(m) => {
          setMsg({ tone: "ok", text: m });
          void refresh();
        }}
      />
    </div>
  );
}

// ---------------------------------------------------------------------------- tree node with drag-drop

const DRAG_TYPE = "application/x-pulse-folder";

function TreeNode({
  f,
  idx,
  depth,
  lang,
  selected,
  expanded,
  setExpanded,
  onSelect,
  edit,
  onDropFolder,
}: {
  f: Folder;
  idx: TreeIndex;
  depth: number;
  lang: string;
  selected: string | null;
  expanded: Set<string>;
  setExpanded: (fn: (s: Set<string>) => Set<string>) => void;
  onSelect: (id: string) => void;
  edit: boolean;
  onDropFolder: (dragId: string, targetId: string) => void;
}) {
  const kids = idx.children.get(f.id) ?? [];
  const isOpen = expanded.has(f.id);
  const [over, setOver] = useState(false);
  const toggle = () =>
    setExpanded((s) => {
      const n = new Set(s);
      if (n.has(f.id)) n.delete(f.id);
      else n.add(f.id);
      return n;
    });

  const onDragStart = (e: DragEvent) => {
    e.dataTransfer.setData(DRAG_TYPE, f.id);
    e.dataTransfer.effectAllowed = "move";
  };
  const onDragOver = (e: DragEvent) => {
    if (!edit || !e.dataTransfer.types.includes(DRAG_TYPE)) return;
    e.preventDefault();
    setOver(true);
  };
  const onDrop = (e: DragEvent) => {
    e.preventDefault();
    setOver(false);
    const id = e.dataTransfer.getData(DRAG_TYPE);
    if (id && id !== f.id) onDropFolder(id, f.id);
  };

  return (
    <li role="treeitem" aria-expanded={kids.length ? isOpen : undefined} aria-selected={selected === f.id}>
      <div
        className="flex items-center gap-1 rounded-md"
        style={{
          paddingLeft: 4 + depth * 14,
          background: over ? "var(--info-soft)" : selected === f.id ? "var(--brand-soft)" : undefined,
          outline: over ? "2px dashed var(--brand)" : undefined,
        }}
        draggable={edit}
        onDragStart={onDragStart}
        onDragOver={onDragOver}
        onDragLeave={() => setOver(false)}
        onDrop={onDrop}
      >
        <button
          className="shrink-0 flex items-center justify-center"
          style={{ width: 22, height: 28, background: "none", border: 0, cursor: kids.length ? "pointer" : "default", color: "var(--text-3)", visibility: kids.length ? "visible" : "hidden" }}
          aria-label={isOpen ? "Collapse" : "Expand"}
          tabIndex={kids.length ? 0 : -1}
          onClick={toggle}
        >
          <span style={{ display: "inline-block", transform: isOpen ? "rotate(90deg)" : undefined, transition: "transform .1s" }}>
            <Icon name="chevron" size={14} />
          </span>
        </button>
        <button
          className="flex items-center gap-2 flex-1 min-w-0 text-left py-1.5"
          style={{ background: "none", border: 0, cursor: "pointer", color: "var(--text)", fontWeight: selected === f.id ? 600 : 400 }}
          onClick={() => onSelect(f.id)}
          onKeyDown={(e) => {
            if (e.key === "ArrowRight" && kids.length && !isOpen) toggle();
            if (e.key === "ArrowLeft" && isOpen) toggle();
          }}
        >
          <Icon name={isOpen ? "folderOpen" : f.icon || "folder"} size={16} />
          <span className="truncate">{folderLabel(f, lang)}</span>
          {edit && (
            <span className="ml-auto muted" aria-hidden="true" title="Drag onto another folder to move">
              ⋮⋮
            </span>
          )}
        </button>
      </div>
      {isOpen && kids.length > 0 && (
        <ul role="group" className="list-none m-0 p-0">
          {kids.map((k) => (
            <TreeNode
              key={k.id}
              f={k}
              idx={idx}
              depth={depth + 1}
              lang={lang}
              selected={selected}
              expanded={expanded}
              setExpanded={setExpanded}
              onSelect={onSelect}
              edit={edit}
              onDropFolder={onDropFolder}
            />
          ))}
        </ul>
      )}
    </li>
  );
}

function RootDrop({ enabled, onDropFolder }: { enabled: boolean; onDropFolder: (id: string) => void }) {
  const [over, setOver] = useState(false);
  if (!enabled) return null;
  return (
    <div
      className="text-xs muted text-center rounded-md mb-1 py-1.5"
      style={{ border: `1px dashed ${over ? "var(--brand)" : "var(--border)"}`, background: over ? "var(--info-soft)" : undefined }}
      onDragOver={(e) => {
        if (e.dataTransfer.types.includes(DRAG_TYPE)) {
          e.preventDefault();
          setOver(true);
        }
      }}
      onDragLeave={() => setOver(false)}
      onDrop={(e) => {
        e.preventDefault();
        setOver(false);
        const id = e.dataTransfer.getData(DRAG_TYPE);
        if (id) onDropFolder(id);
      }}
    >
      Drop here to move to top level
    </div>
  );
}

function SearchResults({ q, onPick }: { q: string; onPick: (tree: string, folder: string) => void }) {
  const navigate = useNavigate();
  const r = useQuery({ queryKey: ["lib-search", q], queryFn: () => library.search(q) });
  if (r.isLoading) return <Spinner />;
  if (r.isError) return <ErrorState error={r.error} />;
  const hits = r.data?.data ?? [];
  if (!hits.length) return <Empty>No folder or report matches "{q}".</Empty>;
  return (
    <ul className="list-none m-0 p-0 card">
      {hits.map((h, i) => (
        <li key={i} style={{ borderBottom: i < hits.length - 1 ? "1px solid var(--border)" : undefined }}>
          <button
            className="w-full flex items-center gap-3 p-3 text-left"
            style={{ background: "none", border: 0, cursor: "pointer", color: "var(--text)" }}
            onClick={() => {
              if (h.type === "item" && h.report_code) navigate(`/reports/view/${encodeURIComponent(h.report_code)}`);
              else if (h.type === "item" && h.url && !h.portal_id) window.open(h.url, "_blank", "noopener");
              else onPick(h.tree, h.folder_id);
            }}
          >
            <Icon name={h.type === "folder" ? "folder" : h.report_code ? "file" : "link"} />
            <span className="min-w-0">
              <span className="block font-semibold">{h.title}</span>
              <span className="block text-xs muted truncate">
                {treeLabel(h.tree)} › {h.path_names.join(" › ")}
              </span>
            </span>
          </button>
        </li>
      ))}
    </ul>
  );
}
