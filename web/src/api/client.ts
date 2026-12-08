import type { Problem } from "./types";

/** Thrown for every non-2xx response; carries the RFC 9457 problem body. */
export class ApiError extends Error {
  status: number;
  problem: Problem;
  constructor(problem: Problem) {
    super(problem.detail || problem.title);
    this.status = problem.status;
    this.problem = problem;
  }
}

export type Method = "GET" | "POST" | "PUT" | "PATCH" | "DELETE";

type MockHandler = (method: Method, path: string, body?: unknown) => Promise<{ status: number; body: unknown }>;

const MOCK = import.meta.env.VITE_MOCK === "1";
let mockHandler: MockHandler | null = null;

async function getMock(): Promise<MockHandler> {
  if (!mockHandler) {
    const m = await import("../mock/server");
    mockHandler = m.handle;
  }
  return mockHandler;
}

let unauthorizedHandler: (() => void) | null = null;
/** The app registers a redirect-to-login here; the client stays router-agnostic. */
export function onUnauthorized(fn: () => void) {
  unauthorizedHandler = fn;
}

export function readCookie(name: string): string | null {
  try {
    const hit = document.cookie.split("; ").find((c) => c.startsWith(name + "="));
    return hit ? decodeURIComponent(hit.slice(name.length + 1)) : null;
  } catch {
    return null;
  }
}

function toProblem(status: number, body: unknown, fallback: string): Problem {
  if (body && typeof body === "object" && "title" in (body as Record<string, unknown>)) {
    const p = body as Problem;
    return { ...p, status: p.status || status };
  }
  if (body && typeof body === "object" && "detail" in (body as Record<string, unknown>)) {
    // FastAPI's default {detail: ...} shape, before the problem handler is installed.
    const d = (body as { detail: unknown }).detail;
    return { title: fallback, status, detail: typeof d === "string" ? d : JSON.stringify(d) };
  }
  return { title: fallback, status, detail: typeof body === "string" ? body.slice(0, 300) : undefined };
}

export interface RequestOptions {
  /** Do not trigger the global 401 redirect (used by the bootstrap /me call on the login page). */
  silent401?: boolean;
}

export async function request<T>(method: Method, path: string, body?: unknown, opts: RequestOptions = {}): Promise<T> {
  let status: number;
  let data: unknown;

  if (MOCK) {
    const handle = await getMock();
    const res = await handle(method, path, body);
    status = res.status;
    data = res.body;
  } else {
    const headers: Record<string, string> = { Accept: "application/json" };
    if (body !== undefined) headers["Content-Type"] = "application/json";
    if (method !== "GET") {
      const csrf = readCookie("pulse_csrf");
      if (csrf) headers["X-CSRF-Token"] = csrf;
    }
    let res: Response;
    try {
      res = await fetch(path, {
        method,
        headers,
        credentials: "same-origin",
        body: body === undefined ? undefined : JSON.stringify(body),
      });
    } catch {
      throw new ApiError({ title: "Network error", status: 0, detail: "Could not reach V2Pulse. Check your connection." });
    }
    status = res.status;
    const text = await res.text();
    try {
      data = text ? JSON.parse(text) : null;
    } catch {
      data = text;
    }
  }

  if (status >= 200 && status < 300) return data as T;
  const problem = toProblem(status, data, status === 403 ? "Not allowed" : status === 404 ? "Not found" : "Request failed");
  if (status === 401 && !opts.silent401 && unauthorizedHandler) unauthorizedHandler();
  throw new ApiError(problem);
}

export const api = {
  get: <T>(path: string, opts?: RequestOptions) => request<T>("GET", path, undefined, opts),
  post: <T>(path: string, body?: unknown) => request<T>("POST", path, body ?? {}),
  put: <T>(path: string, body?: unknown) => request<T>("PUT", path, body ?? {}),
  del: <T>(path: string) => request<T>("DELETE", path),
};

/** Build a query string, skipping empty values. */
export function qs(params: Record<string, string | number | undefined | null>): string {
  const u = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) {
    if (v !== undefined && v !== null && v !== "") u.set(k, String(v));
  }
  const s = u.toString();
  return s ? "?" + s : "";
}
