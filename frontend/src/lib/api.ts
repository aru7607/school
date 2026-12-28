export const API_BASE =
  process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api/v1";

export const WS_BASE =
  process.env.NEXT_PUBLIC_WS_URL || "ws://localhost:8000/ws";

const ACCESS_KEY = "schoolos_access";
const REFRESH_KEY = "schoolos_refresh";

export function getTokens() {
  if (typeof window === "undefined") return { access: null, refresh: null };
  return {
    access: window.localStorage.getItem(ACCESS_KEY),
    refresh: window.localStorage.getItem(REFRESH_KEY),
  };
}

export function setTokens(access: string, refresh?: string) {
  if (typeof window === "undefined") return;
  window.localStorage.setItem(ACCESS_KEY, access);
  if (refresh) window.localStorage.setItem(REFRESH_KEY, refresh);
}

export function clearTokens() {
  if (typeof window === "undefined") return;
  window.localStorage.removeItem(ACCESS_KEY);
  window.localStorage.removeItem(REFRESH_KEY);
}

async function refreshAccessToken(): Promise<string | null> {
  const { refresh } = getTokens();
  if (!refresh) return null;
  try {
    const res = await fetch(`${API_BASE}/auth/refresh/`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ refresh }),
    });
    if (!res.ok) {
      clearTokens();
      return null;
    }
    const data = await res.json();
    if (data.access) {
      setTokens(data.access, data.refresh);
      return data.access;
    }
  } catch {
    return null;
  }
  return null;
}

export class ApiError extends Error {
  status: number;
  details: unknown;
  constructor(message: string, status: number, details?: unknown) {
    super(message);
    this.status = status;
    this.details = details;
  }
}

export async function apiFetch<T = any>(
  path: string,
  options: RequestInit & { auth?: boolean } = {}
): Promise<T> {
  const { auth = true, headers = {}, ...rest } = options;
  const url = path.startsWith("http") ? path : `${API_BASE}${path}`;
  const isFormData = rest.body instanceof FormData;

  const buildHeaders = (token: string | null) => {
    const h: Record<string, string> = {};
    if (!isFormData) h["Content-Type"] = "application/json";
    if (token) h["Authorization"] = `Bearer ${token}`;
    return { ...h, ...(headers as Record<string, string>) };
  };

  let token = auth ? getTokens().access : null;
  let res = await fetch(url, { ...rest, headers: buildHeaders(token) });

  if (res.status === 401 && auth && getTokens().refresh) {
    const newTok = await refreshAccessToken();
    if (newTok) {
      token = newTok;
      res = await fetch(url, { ...rest, headers: buildHeaders(token) });
    }
  }

  if (res.status === 204) return undefined as T;
  const text = await res.text();
  let data: any = null;
  try {
    data = text ? JSON.parse(text) : null;
  } catch {
    data = text;
  }
  if (!res.ok) {
    const msg =
      (data && (data.message || data.detail)) ||
      (typeof data === "string" && data.slice(0, 200)) ||
      `Request failed (${res.status})`;
    throw new ApiError(typeof msg === "string" ? msg : JSON.stringify(msg), res.status, data?.details ?? data);
  }
  return data as T;
}

export async function apiDownload(path: string, filename: string) {
  const token = getTokens().access;
  const res = await fetch(`${API_BASE}${path}`, {
    headers: token ? { Authorization: `Bearer ${token}` } : {},
  });
  if (!res.ok) throw new ApiError(`Export failed (${res.status})`, res.status);
  const blob = await res.blob();
  const url = window.URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  window.URL.revokeObjectURL(url);
}

export function buildWsUrl(path: string): string {
  const token = getTokens().access;
  const sep = path.includes("?") ? "&" : "?";
  return `${WS_BASE}${path}${token ? `${sep}token=${encodeURIComponent(token)}` : ""}`;
}
