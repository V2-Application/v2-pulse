import { useQuery } from "@tanstack/react-query";
import { useEffect, useMemo, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { portals as portalsApi } from "../api/endpoints";
import type { NavItem, Portal } from "../api/types";
import { useI18n } from "../i18n";
import { openPortal } from "../lib/portal";
import { Icon } from "./Icon";

type Item = { kind: "nav"; nav: NavItem } | { kind: "portal"; portal: Portal };

export function CommandPalette({ open, onClose, nav }: { open: boolean; onClose: () => void; nav: NavItem[] }) {
  const { t } = useI18n();
  const navigate = useNavigate();
  const [q, setQ] = useState("");
  const [idx, setIdx] = useState(0);
  const input = useRef<HTMLInputElement>(null);
  const { data } = useQuery({ queryKey: ["portals"], queryFn: portalsApi.list, enabled: open, staleTime: 60_000 });

  useEffect(() => {
    if (open) {
      setQ("");
      setIdx(0);
      setTimeout(() => input.current?.focus(), 0);
    }
  }, [open]);

  const items: Item[] = useMemo(() => {
    const s = q.trim().toLowerCase();
    const navHits = nav
      .filter((n) => !s || n.label.toLowerCase().includes(s) || n.key.includes(s))
      .map((n) => ({ kind: "nav" as const, nav: n }));
    const ps = (data?.data ?? [])
      .filter(
        (p) =>
          !s ||
          [p.name, p.description, p.category, p.owner_dept, p.code, ...(p.tags ?? [])]
            .filter(Boolean)
            .some((x) => String(x).toLowerCase().includes(s)),
      )
      .slice(0, 12)
      .map((p) => ({ kind: "portal" as const, portal: p }));
    return [...navHits, ...ps];
  }, [q, nav, data]);

  if (!open) return null;

  const choose = (it: Item) => {
    onClose();
    if (it.kind === "nav") navigate(it.nav.path);
    else void openPortal(it.portal);
  };

  const onKey = (e: React.KeyboardEvent) => {
    if (e.key === "Escape") onClose();
    else if (e.key === "ArrowDown") {
      e.preventDefault();
      setIdx((i) => Math.min(i + 1, items.length - 1));
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      setIdx((i) => Math.max(i - 1, 0));
    } else if (e.key === "Enter" && items[idx]) {
      e.preventDefault();
      choose(items[idx]);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-start justify-center p-4 pt-[10vh]" role="dialog" aria-modal="true" aria-label={t("shell.search")}>
      <div className="absolute inset-0" style={{ background: "rgb(0 0 0 / 35%)" }} onClick={onClose} />
      <div className="relative card w-full max-w-xl overflow-hidden" onKeyDown={onKey}>
        <div className="flex items-center gap-2 px-3" style={{ borderBottom: "1px solid var(--border)" }}>
          <Icon name="search" />
          <input
            ref={input}
            className="w-full py-3 bg-transparent outline-none"
            style={{ color: "var(--text)", border: 0 }}
            placeholder={t("shell.search")}
            value={q}
            onChange={(e) => {
              setQ(e.target.value);
              setIdx(0);
            }}
            role="combobox"
            aria-expanded="true"
            aria-controls="palette-list"
            aria-activedescendant={items[idx] ? `pal-${idx}` : undefined}
          />
          <kbd className="muted text-xs">Esc</kbd>
        </div>
        <ul id="palette-list" role="listbox" className="max-h-[60vh] overflow-y-auto m-0 p-1 list-none">
          {items.length === 0 && <li className="p-4 muted">{t("portals.none")}</li>}
          {items.map((it, i) => (
            <li
              key={it.kind === "nav" ? "n" + it.nav.key : "p" + it.portal.id}
              id={`pal-${i}`}
              role="option"
              aria-selected={i === idx}
              className="flex items-center gap-3 px-3 py-2 rounded-md cursor-pointer"
              style={{ background: i === idx ? "var(--brand-soft)" : undefined, minHeight: 40 }}
              onMouseEnter={() => setIdx(i)}
              onClick={() => choose(it)}
            >
              {it.kind === "nav" ? (
                <>
                  <Icon name={it.nav.icon || "chevron"} />
                  <span>{it.nav.label}</span>
                  <span className="ml-auto text-xs muted">Page</span>
                </>
              ) : (
                <>
                  <Icon name={it.portal.icon} />
                  <span className="min-w-0 truncate">{it.portal.name}</span>
                  <span className="ml-auto text-xs muted whitespace-nowrap">{it.portal.category}</span>
                  <Icon name="external" size={14} />
                </>
              )}
            </li>
          ))}
        </ul>
      </div>
    </div>
  );
}
