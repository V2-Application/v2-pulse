import { createContext, useCallback, useContext, useMemo, useState, type ReactNode } from "react";

// Shell and page-chrome strings. Data (report names, column names from SAP) stays in English.
const en = {
  "nav.home": "Home",
  "nav.portals": "Portals",
  "nav.reports": "Reports",
  "nav.stores": "Stores",
  "nav.control_tower": "Control Tower",
  "nav.data": "Data",
  "nav.admin": "Admin",
  "shell.search": "Search portals and pages",
  "shell.search_hint": "Ctrl K",
  "shell.theme": "Theme",
  "shell.theme_light": "Light",
  "shell.theme_dark": "Dark",
  "shell.theme_system": "System",
  "shell.language": "Language",
  "shell.logout": "Sign out",
  "shell.scope": "Your scope",
  "shell.menu": "Account menu",
  "shell.more": "More",
  "shell.activity": "My activity",
  "admin.logs": "Logs",
  "common.loading": "Loading…",
  "common.error": "Something went wrong",
  "common.retry": "Try again",
  "common.empty": "Nothing to show",
  "common.as_of": "As of",
  "common.search": "Search",
  "common.all": "All",
  "common.close": "Close",
  "common.save": "Save",
  "common.cancel": "Cancel",
  "common.load_more": "Load more",
  "common.no_access": "You do not have access to this page.",
  "fresh.ok": "Fresh",
  "fresh.stale": "Stale",
  "fresh.late": "Late",
  "fresh.unknown": "Unknown",
  "login.title": "Sign in to V2Pulse",
  "login.subtitle": "One front door for every V2 Retail portal",
  "login.microsoft": "Sign in with Microsoft",
  "login.emp_code": "Employee code",
  "login.password": "Password",
  "login.submit": "Sign in",
  "login.or": "or",
  "login.dev": "Developer sign-in (dev only)",
  "login.failed": "Sign-in failed",
  "home.greeting": "Good day",
  "home.alerts": "Needs attention",
  "home.no_alerts": "No alerts in your scope.",
  "home.pinned": "Pinned portals",
  "home.no_pinned": "Pin portals from the directory to keep them here.",
  "home.recent": "Recently opened",
  "home.scope": "My scope",
  "home.datasets": "Data freshness",
  "home.ct": "Reports status",
  "home.all_portals": "All portals",
  "portals.title": "Portal directory",
  "portals.subtitle": "Every V2 Retail portal in one place. Status is checked automatically.",
  "portals.search": "Search by name, team or tag",
  "portals.pinned": "Pinned",
  "portals.none": "No portal matches your search.",
  "portals.pin": "Pin",
  "portals.unpin": "Unpin",
  "portals.open": "Open",
  "portals.access": "How to get access",
  "status.up": "Up",
  "status.down": "Down",
  "status.degraded": "Slow",
  "status.unknown": "Unknown",
  "status.unchecked": "Not checked",
  "stores.title": "Store directory",
  "ct.title": "Control Tower",
  "ct.reports": "Reports",
  "ct.loads": "SAP & HRMS loads",
  "ct.dfs": "DFS",
  "data.title": "Datasets",
  "data.refresh": "Refresh now",
  "data.history": "History",
  "admin.title": "Administration",
  "admin.users": "Users",
  "admin.roles": "Roles",
  "admin.portals": "Portals",
  "admin.audit": "Audit log",
  "admin.jobs": "Jobs",
};

type Key = keyof typeof en;

const hi: Partial<Record<Key, string>> = {
  "nav.home": "होम",
  "nav.portals": "पोर्टल",
  "nav.reports": "रिपोर्ट",
  "nav.stores": "स्टोर",
  "nav.control_tower": "कंट्रोल टावर",
  "nav.data": "डेटा",
  "nav.admin": "एडमिन",
  "shell.search": "पोर्टल और पेज खोजें",
  "shell.theme": "थीम",
  "shell.theme_light": "लाइट",
  "shell.theme_dark": "डार्क",
  "shell.theme_system": "सिस्टम",
  "shell.language": "भाषा",
  "shell.logout": "साइन आउट",
  "shell.scope": "आपका दायरा",
  "shell.menu": "अकाउंट मेनू",
  "shell.more": "और",
  "shell.activity": "मेरी गतिविधि",
  "admin.logs": "लॉग",
  "common.loading": "लोड हो रहा है…",
  "common.error": "कुछ गलत हो गया",
  "common.retry": "फिर कोशिश करें",
  "common.empty": "दिखाने के लिए कुछ नहीं",
  "common.as_of": "अपडेट",
  "common.search": "खोजें",
  "common.all": "सभी",
  "common.close": "बंद करें",
  "common.save": "सेव करें",
  "common.cancel": "रद्द करें",
  "common.load_more": "और लोड करें",
  "common.no_access": "आपको इस पेज की अनुमति नहीं है।",
  "fresh.ok": "ताज़ा",
  "fresh.stale": "पुराना",
  "fresh.late": "देरी",
  "fresh.unknown": "अज्ञात",
  "login.title": "V2Pulse में साइन इन करें",
  "login.subtitle": "V2 Retail के हर पोर्टल का एक ही दरवाज़ा",
  "login.microsoft": "Microsoft से साइन इन करें",
  "login.emp_code": "कर्मचारी कोड",
  "login.password": "पासवर्ड",
  "login.submit": "साइन इन",
  "login.or": "या",
  "login.failed": "साइन इन नहीं हुआ",
  "home.greeting": "नमस्ते",
  "home.alerts": "ध्यान दें",
  "home.no_alerts": "आपके दायरे में कोई अलर्ट नहीं।",
  "home.pinned": "पिन किए पोर्टल",
  "home.no_pinned": "डायरेक्टरी से पोर्टल पिन करें।",
  "home.recent": "हाल में खोले गए",
  "home.scope": "मेरा दायरा",
  "home.datasets": "डेटा की ताज़गी",
  "home.ct": "रिपोर्ट स्थिति",
  "home.all_portals": "सभी पोर्टल",
  "portals.title": "पोर्टल डायरेक्टरी",
  "portals.subtitle": "V2 Retail के सभी पोर्टल एक जगह। स्थिति अपने-आप जाँची जाती है।",
  "portals.search": "नाम, टीम या टैग से खोजें",
  "portals.pinned": "पिन किए",
  "portals.none": "कोई पोर्टल नहीं मिला।",
  "portals.pin": "पिन",
  "portals.unpin": "अनपिन",
  "portals.open": "खोलें",
  "portals.access": "एक्सेस कैसे पाएं",
  "status.up": "चालू",
  "status.down": "बंद",
  "status.degraded": "धीमा",
  "status.unknown": "अज्ञात",
  "status.unchecked": "जाँच नहीं हुई",
  "stores.title": "स्टोर डायरेक्टरी",
  "admin.title": "एडमिन",
  "admin.users": "यूज़र",
  "admin.roles": "रोल",
  "admin.portals": "पोर्टल",
  "admin.audit": "ऑडिट लॉग",
  "admin.jobs": "जॉब",
};

export type Lang = "en" | "hi";

interface I18n {
  lang: Lang;
  setLang: (l: Lang) => void;
  t: (k: Key) => string;
}

const Ctx = createContext<I18n | null>(null);

function initialLang(): Lang {
  try {
    const v = localStorage.getItem("pulse.lang");
    if (v === "en" || v === "hi") return v;
  } catch {
    /* storage blocked */
  }
  return "en";
}

export function I18nProvider({ children }: { children: ReactNode }) {
  const [lang, setLangState] = useState<Lang>(initialLang);
  const setLang = useCallback((l: Lang) => {
    setLangState(l);
    try {
      localStorage.setItem("pulse.lang", l);
    } catch {
      /* ignore */
    }
    document.documentElement.lang = l;
  }, []);
  const t = useCallback((k: Key) => (lang === "hi" ? hi[k] ?? en[k] : en[k]), [lang]);
  const v = useMemo(() => ({ lang, setLang, t }), [lang, setLang, t]);
  return <Ctx.Provider value={v}>{children}</Ctx.Provider>;
}

export function useI18n(): I18n {
  const c = useContext(Ctx);
  if (!c) throw new Error("useI18n outside I18nProvider");
  return c;
}

export type { Key as I18nKey };
