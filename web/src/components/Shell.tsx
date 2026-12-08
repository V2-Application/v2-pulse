import { useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef, useState, type ReactNode } from "react";
import { NavLink, useNavigate } from "react-router-dom";
import { auth } from "../api/endpoints";
import type { NavItem } from "../api/types";
import { useI18n, type I18nKey } from "../i18n";
import { useMe } from "../lib/session";
import { applyTheme, getTheme, type Theme } from "../lib/theme";
import { CommandPalette } from "./CommandPalette";
import { Icon } from "./Icon";

const NAV_ICON: Record<string, string> = {
  home: "home",
  portals: "grid",
  reports: "folder",
  stores: "store",
  control_tower: "tower",
  "control-tower": "tower",
  data: "database",
  admin: "shield",
};

function navLabel(n: NavItem, t: (k: I18nKey) => string): string {
  const k = `nav.${n.key.replace("-", "_")}` as I18nKey;
  const v = t(k);
  return v === k ? n.label : v;
}

export function Shell({ children }: { children: ReactNode }) {
  const me = useMe();
  const { t, lang, setLang } = useI18n();
  const [palette, setPalette] = useState(false);
  const [menu, setMenu] = useState(false);
  const [theme, setTheme] = useState<Theme>(getTheme);
  const navigate = useNavigate();
  const qc = useQueryClient();
  const menuRef = useRef<HTMLDivElement>(null);

  const nav = me.nav.map((n) => ({ ...n, icon: n.icon || NAV_ICON[n.key] || "chevron", label: navLabel(n, t) }));

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setPalette(true);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  useEffect(() => {
    if (!menu) return;
    const onDown = (e: MouseEvent) => {
      if (menuRef.current && !menuRef.current.contains(e.target as Node)) setMenu(false);
    };
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && setMenu(false);
    document.addEventListener("mousedown", onDown);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("mousedown", onDown);
      document.removeEventListener("keydown", onKey);
    };
  }, [menu]);

  const cycleTheme = () => {
    const next: Theme = theme === "system" ? "light" : theme === "light" ? "dark" : "system";
    setTheme(next);
    applyTheme(next);
  };

  const logout = async () => {
    try {
      await auth.logout();
    } finally {
      qc.clear();
      navigate("/login", { replace: true });
    }
  };

  const themeIcon = theme === "dark" ? "moon" : theme === "light" ? "sun" : "monitor";
  const themeLabel = t(theme === "dark" ? "shell.theme_dark" : theme === "light" ? "shell.theme_light" : "shell.theme_system");

  const mobileNav = nav.slice(0, nav.length > 5 ? 4 : 5);
  const overflow = nav.length > 5 ? nav.slice(4) : [];

  return (
    <div className="min-h-screen flex">
      <a href="#main" className="sr-only focus:not-sr-only focus:absolute focus:top-2 focus:left-2 btn z-50">
        Skip to content
      </a>

      {/* Desktop rail */}
      <aside
        className="hidden md:flex flex-col w-56 shrink-0 sticky top-0 h-screen"
        style={{ background: "var(--surface)", borderRight: "1px solid var(--border)" }}
        aria-label="Main navigation"
      >
        <div className="flex items-center gap-2 px-4 h-14" style={{ borderBottom: "1px solid var(--border)" }}>
          <Logo />
          <span className="font-semibold text-base">V2Pulse</span>
        </div>
        <nav className="flex-1 p-2 flex flex-col gap-1">
          {nav.map((n) => (
            <NavLink
              key={n.key}
              to={n.path}
              end={n.path === "/"}
              className="flex items-center gap-3 px-3 rounded-md no-underline"
              style={({ isActive }) => ({
                minHeight: 40,
                color: isActive ? "var(--text)" : "var(--text-2)",
                background: isActive ? "var(--brand-soft)" : "transparent",
                fontWeight: isActive ? 600 : 500,
              })}
            >
              <Icon name={n.icon} />
              {n.label}
            </NavLink>
          ))}
        </nav>
        <div className="p-3 text-xs muted" style={{ borderTop: "1px solid var(--border)" }}>
          V2 Retail intranet
        </div>
      </aside>

      <div className="flex-1 min-w-0 flex flex-col">
        <header
          className="sticky top-0 z-30 flex items-center gap-2 px-3 md:px-5 h-14"
          style={{ background: "var(--surface)", borderBottom: "1px solid var(--border)" }}
        >
          <span className="md:hidden flex items-center gap-2 font-semibold">
            <Logo />
          </span>
          <button
            className="btn flex-1 md:flex-none md:w-80 justify-start muted"
            onClick={() => setPalette(true)}
            aria-label={t("shell.search")}
            aria-keyshortcuts="Control+K"
          >
            <Icon name="search" />
            <span className="truncate">{t("shell.search")}</span>
            <kbd className="ml-auto text-xs hidden md:inline">{t("shell.search_hint")}</kbd>
          </button>
          <span
            className="hidden lg:inline-flex chip"
            style={{ cursor: "default" }}
            title={me.scope.nodes.map((n) => `${n.type}: ${n.name}`).join("\n")}
            aria-label={`${t("shell.scope")}: ${me.scope.label}`}
          >
            <Icon name="store" size={14} />
            {me.scope.label}
          </span>
          <div className="ml-auto flex items-center gap-1">
            <button
              className="btn btn-sm"
              onClick={() => setLang(lang === "en" ? "hi" : "en")}
              aria-label={t("shell.language")}
              title={t("shell.language")}
            >
              {lang === "en" ? "हिं" : "EN"}
            </button>
            <button className="btn btn-sm hidden sm:inline-flex" onClick={cycleTheme} aria-label={`${t("shell.theme")}: ${themeLabel}`} title={`${t("shell.theme")}: ${themeLabel}`}>
              <Icon name={themeIcon} />
            </button>
            <div className="relative" ref={menuRef}>
              <button className="btn btn-sm" aria-haspopup="menu" aria-expanded={menu} aria-label={t("shell.menu")} onClick={() => setMenu((m) => !m)}>
                <Icon name="user" />
                <span className="hidden sm:inline max-w-36 truncate">{me.user.display_name}</span>
              </button>
              {menu && (
                <div role="menu" className="absolute right-0 mt-1 w-72 card p-2 z-40">
                  <div className="px-2 py-2">
                    <div className="font-semibold">{me.user.display_name}</div>
                    <div className="text-xs muted">
                      {me.user.emp_code}
                      {me.user.designation ? ` · ${me.user.designation}` : ""}
                    </div>
                    {me.user.location && (
                      <div className="text-xs muted">
                        {me.user.location.code} · {me.user.location.name}
                      </div>
                    )}
                    <div className="text-xs mt-2">
                      <span className="muted">{t("shell.scope")}:</span> {me.scope.label}
                    </div>
                    {me.roles.length > 0 && <div className="text-xs muted mt-1">{me.roles.join(", ")}</div>}
                  </div>
                  <NavLink role="menuitem" to="/me/activity" className="btn w-full justify-start no-underline" onClick={() => setMenu(false)}>
                    <Icon name="clock" /> {t("shell.activity")}
                  </NavLink>
                  <button role="menuitem" className="btn w-full justify-start sm:hidden mt-1" onClick={cycleTheme}>
                    <Icon name={themeIcon} /> {t("shell.theme")}: {themeLabel}
                  </button>
                  <button role="menuitem" className="btn w-full justify-start mt-1" onClick={logout}>
                    <Icon name="logout" /> {t("shell.logout")}
                  </button>
                </div>
              )}
            </div>
          </div>
        </header>

        <main id="main" className="flex-1 min-w-0 p-4 md:p-6 pb-24 md:pb-6 w-full max-w-[1400px] mx-auto box-border">
          {children}
        </main>
      </div>

      {/* Phone bottom bar */}
      <nav
        className="md:hidden fixed bottom-0 inset-x-0 z-30 flex"
        style={{ background: "var(--surface)", borderTop: "1px solid var(--border)", paddingBottom: "env(safe-area-inset-bottom)" }}
        aria-label="Main navigation"
      >
        {mobileNav.map((n) => (
          <NavLink
            key={n.key}
            to={n.path}
            end={n.path === "/"}
            className="flex-1 flex flex-col items-center justify-center gap-0.5 no-underline text-[11px]"
            style={({ isActive }) => ({ minHeight: 56, color: isActive ? "var(--brand)" : "var(--text-2)", fontWeight: isActive ? 600 : 500 })}
          >
            <Icon name={n.icon} size={20} />
            <span className="truncate max-w-full px-1">{n.label}</span>
          </NavLink>
        ))}
        {overflow.length > 0 && <MoreMenu items={overflow} label={t("shell.more")} />}
      </nav>

      <CommandPalette open={palette} onClose={() => setPalette(false)} nav={nav} />
    </div>
  );
}

function MoreMenu({ items, label }: { items: (NavItem & { icon: string })[]; label: string }) {
  const [open, setOpen] = useState(false);
  return (
    <div className="flex-1 relative">
      <button
        className="w-full flex flex-col items-center justify-center gap-0.5 text-[11px]"
        style={{ minHeight: 56, color: "var(--text-2)", background: "transparent", border: 0 }}
        aria-haspopup="menu"
        aria-expanded={open}
        onClick={() => setOpen((o) => !o)}
      >
        <Icon name="menu" size={20} />
        {label}
      </button>
      {open && (
        <div role="menu" className="absolute bottom-full right-1 mb-2 card p-1 w-48">
          {items.map((n) => (
            <NavLink key={n.key} to={n.path} role="menuitem" onClick={() => setOpen(false)} className="flex items-center gap-2 px-3 no-underline" style={{ minHeight: 44, color: "var(--text)" }}>
              <Icon name={n.icon} />
              {n.label}
            </NavLink>
          ))}
        </div>
      )}
    </div>
  );
}

export function Logo() {
  return (
    <svg width="26" height="26" viewBox="0 0 32 32" aria-hidden="true">
      <rect width="32" height="32" rx="8" fill="var(--brand)" />
      <path d="M5 17h5l3-7 5 14 3-7h6" stroke="var(--brand-ink)" strokeWidth="2.5" fill="none" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}
