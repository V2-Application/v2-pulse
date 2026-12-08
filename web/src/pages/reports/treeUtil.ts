import type { Folder, FolderItem, Tree } from "../../api/types";

export interface TreeIndex {
  byId: Map<string, Folder>;
  children: Map<string | null, Folder[]>;
  items: Map<string, FolderItem[]>;
}

export function indexTree(t: Tree | undefined): TreeIndex {
  const byId = new Map<string, Folder>();
  const children = new Map<string | null, Folder[]>();
  const items = new Map<string, FolderItem[]>();
  for (const f of t?.folders ?? []) {
    byId.set(f.id, f);
    const k = f.parent_id ?? null;
    children.set(k, [...(children.get(k) ?? []), f]);
  }
  for (const list of children.values()) list.sort((a, b) => a.sort_order - b.sort_order || a.name.localeCompare(b.name));
  for (const it of t?.items ?? []) items.set(it.folder_id, [...(items.get(it.folder_id) ?? []), it]);
  for (const list of items.values()) list.sort((a, b) => a.sort_order - b.sort_order || a.title.localeCompare(b.title));
  return { byId, children, items };
}

/** Folders from the root down to (and including) id. */
export function pathTo(idx: TreeIndex, id: string | null): Folder[] {
  const out: Folder[] = [];
  let cur = id ? idx.byId.get(id) : undefined;
  const seen = new Set<string>();
  while (cur && !seen.has(cur.id)) {
    seen.add(cur.id);
    out.unshift(cur);
    cur = cur.parent_id ? idx.byId.get(cur.parent_id) : undefined;
  }
  return out;
}

/** True when candidate is id itself or sits anywhere below it (a folder cannot move there). */
export function isInSubtree(idx: TreeIndex, id: string, candidate: string | null): boolean {
  let cur = candidate ? idx.byId.get(candidate) : undefined;
  while (cur) {
    if (cur.id === id) return true;
    cur = cur.parent_id ? idx.byId.get(cur.parent_id) : undefined;
  }
  return false;
}

export function folderLabel(f: Folder, lang: string): string {
  return lang === "hi" && f.name_hi ? f.name_hi : f.name;
}

export function treeLabel(tree: string): string {
  if (tree === "central") return "Central";
  return tree.startsWith("dept:") ? tree.slice(5) : tree;
}
