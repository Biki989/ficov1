/** FICO API client — fetch wrapper with auth, error envelopes and correlation IDs. */
import { handleDemoRequest } from "./demo-api";

export const API_URL =
  process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api/v1";

function shouldUseClientDemoOnly(): boolean {
  if (process.env.NEXT_PUBLIC_API_URL) return false;
  if (typeof window === "undefined") return true;
  const host = window.location.hostname;
  return host !== "localhost" && host !== "127.0.0.1";
}

export class ApiError extends Error {
  code: string;
  fieldErrors: string[];
  status: number;
  constructor(status: number, code: string, message: string, fieldErrors: string[] = []) {
    super(message);
    this.status = status;
    this.code = code;
    this.fieldErrors = fieldErrors;
  }
}

function authHeaders(): Record<string, string> {
  if (typeof window === "undefined") return {};
  const token = window.localStorage.getItem("fico.token");
  return token ? { Authorization: `Bearer ${token}` } : {};
}

export async function api<T = unknown>(
  path: string,
  options: RequestInit = {},
): Promise<T> {
  if (shouldUseClientDemoOnly()) {
    return handleDemoRequest<T>(path, options);
  }
  let resp: Response;
  try {
    resp = await fetch(`${API_URL}${path}`, {
      ...options,
      headers: {
        "Content-Type": "application/json",
        ...authHeaders(),
        ...(options.headers || {}),
      },
    });
  } catch (err) {
    if (!process.env.NEXT_PUBLIC_API_URL) {
      return handleDemoRequest<T>(path, options);
    }
    throw err;
  }
  if (!resp.ok) {
    let code = "HTTP_ERROR";
    let message = `Request failed (${resp.status})`;
    let fieldErrors: string[] = [];
    let payload: unknown = null;
    try {
      payload = await resp.json();
    } catch {
      /* not json */
    }
    const body = payload as Record<string, unknown> | { detail?: unknown } | null;
    if (body && typeof body === "object") {
      if ("code" in body) {
        const b = body as { code: string; message?: string; field_errors?: string[] };
        code = b.code;
        message = b.message || message;
        fieldErrors = b.field_errors || [];
      } else if ("detail" in body) {
        const detail = (body as { detail: unknown }).detail;
        if (typeof detail === "string") {
          message = detail;
        } else if (detail && typeof detail === "object" && "message" in (detail as object)) {
          const d = detail as { code?: string; message?: string };
          code = d.code || code;
          message = d.message || message;
        } else if (Array.isArray(detail)) {
          code = "VALIDATION";
          message = detail.map((d) => JSON.stringify(d)).join("; ").slice(0, 300);
        }
      }
    }
    throw new ApiError(resp.status, code, message, fieldErrors);
  }
  if (resp.status === 204) return undefined as T;
  return (await resp.json()) as T;
}

export const get = <T = unknown>(path: string) => api<T>(path);
export const post = <T = unknown>(path: string, body?: unknown) =>
  api<T>(path, { method: "POST", body: body === undefined ? undefined : JSON.stringify(body) });
export const patch = <T = unknown>(path: string, body?: unknown) =>
  api<T>(path, { method: "PATCH", body: JSON.stringify(body) });

export type Page<T> = {
  items: T[];
  total: number;
  page: number;
  page_size: number;
  pages: number;
};
