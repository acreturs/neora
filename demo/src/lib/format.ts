/** Beginn des heutigen Tages in Europe/Berlin als ISO-Zeitpunkt (für das Tagesbudget). */
export function startOfTodayBerlin(): string {
  const now = new Date();
  const parts = new Intl.DateTimeFormat("en-GB", {
    timeZone: "Europe/Berlin", hour: "2-digit", minute: "2-digit", second: "2-digit", hour12: false,
  }).formatToParts(now);
  const g = (t: string) => Number(parts.find((p) => p.type === t)?.value ?? 0);
  const secs = (g("hour") % 24) * 3600 + g("minute") * 60 + g("second");
  return new Date(now.getTime() - secs * 1000 - now.getMilliseconds()).toISOString();
}

export const usd = (v: number | null | undefined, digits = 2) =>
  v == null ? "–" : `${Number(v).toFixed(v > 0 && v < 0.01 ? 4 : digits).replace(".", ",")} $`;
export const pct = (v: number | null | undefined) => (v == null ? "–" : `${(v * 100).toFixed(0)} %`);
export const ms = (v: number | null | undefined) =>
  v == null ? "–" : v >= 10000 ? `${(v / 1000).toFixed(0)} s` : v >= 1000 ? `${(v / 1000).toFixed(1).replace(".", ",")} s` : `${Math.round(v)} ms`;
export const dauer = (s: number) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, "0")}`;
export const zeit = (iso: string | null | undefined) =>
  iso ? new Date(iso).toLocaleString("de-DE", { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" }) : "–";
export const kurzId = (id: string) => id.slice(0, 8);

export function feldWert(v: unknown, einheit = ""): string {
  if (v === true) return "ja";
  if (v === false) return "nein";
  if (v == null) return "offen";
  return `${String(v).replace(".", ",")}${einheit}`;
}

/** Zerlegt eine Bewertungsantwort in die Kopfzeile "URTEIL: …" und den Rest. */
export function splitUrteil(answer: string | null | undefined): { urteil: string | null; rest: string } {
  const a = (answer ?? "").trimStart();
  const m = a.match(/^\**\s*URTEIL\s*:\**\s*(.+?)\**\s*(?:\n|$)/i);
  if (!m) return { urteil: null, rest: a };
  return { urteil: m[1].trim(), rest: a.slice(m[0].length).trimStart() };
}

/** Zeilenweiser Diff (LCS) für Prompt-Versionen. */
export function lineDiff(a: string, b: string): { t: "gleich" | "weg" | "neu"; s: string }[] {
  const x = a.split("\n"), y = b.split("\n");
  const n = x.length, m = y.length;
  const d: number[][] = Array.from({ length: n + 1 }, () => new Array<number>(m + 1).fill(0));
  for (let i = n - 1; i >= 0; i--) for (let j = m - 1; j >= 0; j--) d[i][j] = x[i] === y[j] ? d[i + 1][j + 1] + 1 : Math.max(d[i + 1][j], d[i][j + 1]);
  const out: { t: "gleich" | "weg" | "neu"; s: string }[] = [];
  let i = 0, j = 0;
  while (i < n && j < m) {
    if (x[i] === y[j]) { out.push({ t: "gleich", s: x[i] }); i++; j++; }
    else if (d[i + 1][j] >= d[i][j + 1]) out.push({ t: "weg", s: x[i++] });
    else out.push({ t: "neu", s: y[j++] });
  }
  while (i < n) out.push({ t: "weg", s: x[i++] });
  while (j < m) out.push({ t: "neu", s: y[j++] });
  return out;
}

/** Kleiner CSV-Parser (Komma oder Semikolon, Anführungszeichen, Zeilenumbrüche in Feldern). */
export function parseCsv(src: string): Record<string, string>[] {
  const text = src.replace(/^﻿/, "");
  const first = text.split("\n")[0] ?? "";
  const sep = (first.match(/;/g)?.length ?? 0) > (first.match(/,/g)?.length ?? 0) ? ";" : ",";
  const rows: string[][] = [];
  let row: string[] = [], cur = "", q = false;
  for (let i = 0; i < text.length; i++) {
    const c = text[i];
    if (q) {
      if (c === '"' && text[i + 1] === '"') { cur += '"'; i++; }
      else if (c === '"') q = false;
      else cur += c;
    } else if (c === '"') q = true;
    else if (c === sep) { row.push(cur); cur = ""; }
    else if (c === "\n") { row.push(cur); rows.push(row); row = []; cur = ""; }
    else if (c !== "\r") cur += c;
  }
  if (cur || row.length) { row.push(cur); rows.push(row); }
  const head = (rows.shift() ?? []).map((h) => h.trim().toLowerCase());
  return rows.filter((r) => r.some((v) => v.trim())).map((r) => Object.fromEntries(head.map((h, i) => [h, (r[i] ?? "").trim()])));
}
