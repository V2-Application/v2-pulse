import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState, type FormEvent } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { ApiError } from "../api/client";
import { auth, me as meApi } from "../api/endpoints";
import { Icon } from "../components/Icon";
import { Logo } from "../components/Shell";
import { Spinner } from "../components/ui";
import { useI18n } from "../i18n";

function safeNext(v: string | null): string {
  // Only same-site relative paths; never redirect to another origin.
  return v && v.startsWith("/") && !v.startsWith("//") ? v : "/";
}

export default function LoginPage() {
  const { t, lang, setLang } = useI18n();
  const [params] = useSearchParams();
  const next = safeNext(params.get("next"));
  const navigate = useNavigate();
  const qc = useQueryClient();
  const [empCode, setEmpCode] = useState("");
  const [password, setPassword] = useState("");
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const providers = useQuery({ queryKey: ["providers"], queryFn: auth.providers, retry: false });
  const ids = new Set((providers.data?.providers ?? []).map((p) => p.id));
  const devUsers = useQuery({ queryKey: ["devUsers"], queryFn: auth.devUsers, enabled: ids.has("dev"), retry: false });

  // Already signed in? Skip the form.
  useEffect(() => {
    meApi
      .get(true)
      .then(() => navigate(next, { replace: true }))
      .catch(() => {
        /* not signed in */
      });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const done = async () => {
    await qc.invalidateQueries({ queryKey: ["me"] });
    navigate(next, { replace: true });
  };

  const submitLocal = async (e: FormEvent) => {
    e.preventDefault();
    setErr(null);
    setBusy(true);
    try {
      await auth.localLogin(empCode.trim().toUpperCase(), password);
      await done();
    } catch (ex) {
      setErr(ex instanceof ApiError ? ex.problem.detail || ex.problem.title : t("login.failed"));
    } finally {
      setBusy(false);
    }
  };

  const devLogin = async (code: string) => {
    setErr(null);
    try {
      await auth.devLogin(code);
      await done();
    } catch (ex) {
      setErr(ex instanceof ApiError ? ex.problem.detail || ex.problem.title : t("login.failed"));
    }
  };

  const entra = providers.data?.providers.find((p) => p.id === "entra");
  const local = providers.data?.providers.find((p) => p.id === "local");

  return (
    <div className="min-h-screen flex items-center justify-center p-4">
      <div className="w-full max-w-md">
        <div className="flex items-center justify-between mb-6">
          <div className="flex items-center gap-2">
            <Logo />
            <span className="text-lg font-semibold">V2Pulse</span>
          </div>
          <button className="btn btn-sm" onClick={() => setLang(lang === "en" ? "hi" : "en")} aria-label={t("shell.language")}>
            {lang === "en" ? "हिं" : "EN"}
          </button>
        </div>
        <div className="card p-6">
          <h1 className="text-xl font-semibold m-0">{t("login.title")}</h1>
          <p className="muted mt-1 mb-5">{t("login.subtitle")}</p>

          {providers.isLoading && <Spinner />}
          {providers.isError && (
            <p role="alert" style={{ color: "var(--bad)" }}>
              {t("common.error")}
            </p>
          )}

          {entra && (
            <a
              className="btn btn-primary w-full no-underline"
              style={{ minHeight: 44 }}
              href={`${entra.url ?? "/auth/entra/login"}${(entra.url ?? "").includes("?") ? "&" : "?"}next=${encodeURIComponent(next)}`}
            >
              <svg width="18" height="18" viewBox="0 0 21 21" aria-hidden="true">
                <rect x="1" y="1" width="9" height="9" fill="#f25022" />
                <rect x="11" y="1" width="9" height="9" fill="#7fba00" />
                <rect x="1" y="11" width="9" height="9" fill="#00a4ef" />
                <rect x="11" y="11" width="9" height="9" fill="#ffb900" />
              </svg>
              {entra.label || t("login.microsoft")}
            </a>
          )}

          {entra && local && (
            <div className="flex items-center gap-3 my-4 muted text-xs" aria-hidden="true">
              <span className="flex-1 h-px" style={{ background: "var(--border)" }} />
              {t("login.or")}
              <span className="flex-1 h-px" style={{ background: "var(--border)" }} />
            </div>
          )}

          {local && (
            <form onSubmit={submitLocal} noValidate>
              <div className="mb-3">
                <label className="label" htmlFor="emp">
                  {t("login.emp_code")}
                </label>
                <input
                  id="emp"
                  className="input"
                  autoComplete="username"
                  autoCapitalize="characters"
                  placeholder="V12345"
                  value={empCode}
                  onChange={(e) => setEmpCode(e.target.value)}
                  required
                />
              </div>
              <div className="mb-4">
                <label className="label" htmlFor="pw">
                  {t("login.password")}
                </label>
                <input id="pw" className="input" type="password" autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} required />
              </div>
              <button className={`btn w-full ${entra ? "" : "btn-primary"}`} type="submit" disabled={busy || !empCode || !password} style={{ minHeight: 44 }}>
                {t("login.submit")}
              </button>
            </form>
          )}

          {err && (
            <p role="alert" className="mt-3" style={{ color: "var(--bad)" }}>
              {err}
            </p>
          )}

          {ids.has("dev") && (
            <div className="mt-6 pt-4" style={{ borderTop: "1px dashed var(--border)" }}>
              <p className="label">{t("login.dev")}</p>
              {devUsers.isLoading && <Spinner />}
              <ul className="list-none m-0 p-0 flex flex-col gap-1 max-h-72 overflow-y-auto">
                {(devUsers.data?.users ?? []).map((u) => (
                  <li key={u.emp_code}>
                    <button className="btn w-full justify-start text-left" style={{ minHeight: 44, height: "auto", padding: "6px 12px" }} onClick={() => devLogin(u.emp_code)}>
                      <Icon name="user" />
                      <span className="min-w-0">
                        <span className="block font-semibold truncate">
                          {u.display_name} <span className="muted font-normal">· {u.emp_code}</span>
                        </span>
                        <span className="block text-xs muted truncate">
                          {u.roles.join(", ")}
                          {u.location ? ` · ${typeof u.location === "string" ? u.location : u.location.code}` : ""}
                        </span>
                      </span>
                    </button>
                  </li>
                ))}
              </ul>
            </div>
          )}
        </div>
        <p className="text-xs muted text-center mt-4">Authorised V2 Retail staff only. Sign-ins are logged.</p>
      </div>
    </div>
  );
}
