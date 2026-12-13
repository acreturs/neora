/** POST an die eigenen Route Handler; liefert Daten oder eine anzeigbare Fehlermeldung. */
export async function api<T = unknown>(path: string, body: unknown | FormData): Promise<{ ok: true; data: T } | { ok: false; status: number; error: string }> {
  let res: Response;
  try {
    res = await fetch(path, body instanceof FormData
      ? { method: "POST", body }
      : { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  } catch {
    return { ok: false, status: 0, error: "No connection to the local server." };
  }
  const raw = await res.text();
  let j: Record<string, unknown> | null = null;
  try { j = raw ? JSON.parse(raw) : null; } catch { j = null; }
  if (!res.ok) return { ok: false, status: res.status, error: typeof j?.error === "string" ? j.error : `Server error ${res.status}.` };
  return { ok: true, data: j as T };
}
