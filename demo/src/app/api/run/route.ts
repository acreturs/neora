import { NextResponse } from "next/server";

// Reicht die Anfrage der Demo an das lokale Python-Backend weiter (backend/server.py).
const BACKEND = process.env.BACKEND_URL ?? "http://127.0.0.1:8000";
export const maxDuration = 300;

export async function POST(req: Request) {
  const form = await req.formData();
  try {
    const res = await fetch(`${BACKEND}/run`, { method: "POST", body: form, signal: AbortSignal.timeout(280_000) });
    const text = await res.text();
    if (!res.ok) {
      let detail = text;
      try { detail = JSON.parse(text).detail ?? text; } catch { /* Text bleibt */ }
      return NextResponse.json({ error: String(detail).slice(0, 800) }, { status: res.status });
    }
    return new NextResponse(text, { headers: { "Content-Type": "application/json" } });
  } catch {
    return NextResponse.json({ error: `Local backend not reachable at ${BACKEND}. Start it with ./start.sh or see README.` }, { status: 502 });
  }
}
