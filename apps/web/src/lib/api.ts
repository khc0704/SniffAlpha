// Thin fetch wrapper for the SniffAlpha API (docs/CONTRACTS.md §2).
// - same-origin `/api/*` (rewritten by next.config to the FastAPI server) so the httpOnly cookie flows
// - every non-safe method carries the CSRF header `X-Requested-With: sniffalpha`
// - errors are normalised into ApiError({detail, code, status})

export class ApiError extends Error {
  status: number;
  code: string;
  detail: string;

  constructor(status: number, detail: string, code: string) {
    super(detail);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.detail = detail;
  }
}

type Method = "GET" | "POST" | "PUT" | "PATCH" | "DELETE";

const UNSAFE: ReadonlySet<Method> = new Set(["POST", "PUT", "PATCH", "DELETE"]);

function detailFrom(body: unknown, fallback: string): { detail: string; code: string } {
  if (body && typeof body === "object" && "detail" in body) {
    const b = body as { detail: unknown; code?: unknown };
    const raw = b.detail;
    const code = typeof b.code === "string" ? b.code : "error";
    if (typeof raw === "string") return { detail: raw, code };
    // FastAPI validation errors: detail is a list of {loc, msg}
    if (Array.isArray(raw)) {
      const msgs = raw
        .map((d) => (d && typeof d === "object" && "msg" in d ? String((d as { msg: unknown }).msg) : ""))
        .filter(Boolean);
      return { detail: msgs.join("；") || fallback, code: code === "error" ? "validation_error" : code };
    }
  }
  return { detail: fallback, code: "error" };
}

export async function api<T>(path: string, init: { method?: Method; body?: unknown; signal?: AbortSignal } = {}): Promise<T> {
  const method = init.method ?? "GET";
  const headers: Record<string, string> = { Accept: "application/json" };
  if (UNSAFE.has(method)) headers["X-Requested-With"] = "sniffalpha";
  if (init.body !== undefined) headers["Content-Type"] = "application/json";

  let res: Response;
  try {
    res = await fetch(path.startsWith("/api") ? path : `/api${path}`, {
      method,
      headers,
      body: init.body !== undefined ? JSON.stringify(init.body) : undefined,
      credentials: "same-origin",
      cache: "no-store",
      signal: init.signal,
    });
  } catch (err) {
    if (err instanceof DOMException && err.name === "AbortError") throw err;
    throw new ApiError(0, "無法連線到 SniffAlpha API（後端可能尚未啟動）", "network_error");
  }

  if (res.status === 204) return undefined as T;

  const text = await res.text();
  let body: unknown = null;
  if (text) {
    try {
      body = JSON.parse(text);
    } catch {
      body = null;
    }
  }

  if (!res.ok) {
    const fallback =
      res.status >= 500 ? `伺服器錯誤（HTTP ${res.status}）` : `請求失敗（HTTP ${res.status}）`;
    const { detail, code } = detailFrom(body, fallback);
    throw new ApiError(res.status, detail, code);
  }
  return body as T;
}

export const isUnauthorized = (err: unknown) => err instanceof ApiError && err.status === 401;

export function errorMessage(err: unknown): string {
  if (err instanceof ApiError) return err.detail;
  if (err instanceof Error) return err.message;
  return "未知錯誤";
}
