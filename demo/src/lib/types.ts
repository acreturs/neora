export type Kategorie = "rot" | "gelb" | "gruen" | "schwarz";
export const KATEGORIEN: Kategorie[] = ["rot", "gelb", "gruen", "schwarz"];
export const KAT_LABEL: Record<string, string> = { rot: "Rot", gelb: "Gelb", gruen: "Grün", schwarz: "Schwarz" };
export const KAT_SUB: Record<string, string> = {
  rot: "SK I – sofort",
  gelb: "SK II – dringend",
  gruen: "SK III – nicht dringend",
  schwarz: "ohne Lebenszeichen",
};
// Vollständige Klassennamen, damit Tailwind sie findet.
export const KAT_BG: Record<string, string> = {
  rot: "bg-rot text-white",
  gelb: "bg-gelb text-[#1c1500]",
  gruen: "bg-gruen text-white",
  schwarz: "bg-schwarz text-white",
};

export type FeldTyp = "bool" | "int" | "float";
export const FELDER: { key: string; label: string; kurz: string; typ: FeldTyp; einheit?: string }[] = [
  { key: "kritische_blutung", label: "Kritische Blutung", kurz: "Blutung", typ: "bool" },
  { key: "gehfaehig", label: "Gehfähig", kurz: "Gehfähig", typ: "bool" },
  { key: "atmet", label: "Atmet", kurz: "Atmet", typ: "bool" },
  { key: "atemfrequenz", label: "Atemfrequenz", kurz: "AF", typ: "int", einheit: "/min" },
  { key: "radialispuls", label: "Radialispuls", kurz: "Puls", typ: "bool" },
  { key: "rekap_sek", label: "Rekapillarisierung", kurz: "Rekap", typ: "float", einheit: " s" },
  { key: "befolgt", label: "Befolgt Aufforderungen", kurz: "Befolgt", typ: "bool" },
];
export const FELD_LABEL: Record<string, string> = Object.fromEntries(FELDER.map((f) => [f.key, f.label]));

export const HARNESSES = [
  { key: "kern", label: "kern", hint: "Vorschlag Nachtlauf: Modell notiert nur Befunde mit Zitat, Gegencheck, Code entscheidet und fragt nach" },
  { key: "regex", label: "regex", hint: "nur Regeln, kein Modell (Baseline)" },
  { key: "direct", label: "direct", hint: "Modell nennt die Kategorie selbst" },
  { key: "extract", label: "extract", hint: "Modell extrahiert Felder, Engine entscheidet" },
  { key: "extract_checked", label: "extract_checked", hint: "wie extract, plus Gegenchecks" },
  { key: "frei", label: "frei", hint: "Kein eingebauter Baum: das Wissen kommt komplett aus Prompt und Instruktionen; der Code prüft nur die Zitate" },
  { key: "fallwahl", label: "fallwahl", hint: "Modell wählt einen Fall und belegt jeden Punkt mit Zitat; der Code prüft und fragt nach" },
] as const;
/** Methoden in der Reihenfolge der Auswahl im Labor, mit Klartext für Leute ohne Programmiererfahrung. */
export const METHODEN: { key: string; label: string; kurz: string; text: string; entscheidet: string }[] = [
  { key: "kern", label: "Kern – Vorschlag aus dem Nachtlauf (Gemma-4 E4B)", kurz: "Kern (Vorschlag)",
    text: "Das Modell notiert nur, was gesagt wurde (je Befund Zitat + ja/nein/nicht gesagt). Der Code prüft die Zitate, lässt kritische Befunde vom Modell gegenchecken, entscheidet nach mSTaRT und wählt die Rückfrage mit dem größten Nutzen. Ablauf genau ansehen: Tab „Architektur“.",
    entscheidet: "Der Code entscheidet die Kategorie nach mSTaRT (protokoll.py). Das Modell liefert nur belegte Befunde und beantwortet Gegenchecks." },
  { key: "frei", label: "Frei – Wissen nur aus euren Instruktionen", kurz: "Instruktionen",
    text: "Kein eingebauter Baum. Das Modell entscheidet und fragt selbst nach – nur anhand eurer Instruktionen. Der Code prüft lediglich, ob die Zitate wirklich gesagt wurden.",
    entscheidet: "Das Modell entscheidet die Kategorie. Der Code prüft nur die Zitate und verwirft Belege, die nicht gesagt wurden." },
  { key: "fallwahl", label: "Fallwahl – eingebauter mSTaRT-Baum (7 Fälle)", kurz: "Baum, Code entscheidet",
    text: "Das Modell belegt die Punkte der Checkliste mit Zitaten. Der Code gleicht sie mit den Fällen ab, entscheidet die Kategorie und stellt die Rückfragen. Regeln aus euren Instruktionen (JSON) oder eingebauter mSTaRT.",
    entscheidet: "Der Code entscheidet die Kategorie anhand der Fall-Tabelle – eurer eigenen aus den Instruktionen (JSON) oder der eingebauten mSTaRT-Tabelle. Das Modell liefert nur belegte Befunde." },
  { key: "extract_checked", label: "Extraktion – eingebauter mSTaRT-Baum, Felder", kurz: "Felder-Extraktion",
    text: "Das Modell füllt die mSTaRT-Felder (Gehfähigkeit, Atmung, Puls …) aus. Der Code prüft sie gegen und entscheidet über den eingebauten mSTaRT-Baum.",
    entscheidet: "Der Code entscheidet die Kategorie über den mSTaRT-Baum. Das Modell liefert nur die Felder." },
  { key: "direct", label: "Direkt – Modell nennt nur die Kategorie", kurz: "Baseline",
    text: "Das Modell nennt ohne Zwischenschritte eine Kategorie. Keine Belege, keine Prüfung.",
    entscheidet: "Das Modell entscheidet die Kategorie allein; der Code prüft nichts." },
  { key: "regex", label: "Nur Regeln, kein Modell", kurz: "Baseline ohne Modell",
    text: "Feste Textregeln ohne Sprachmodell – als Vergleichsbasis. Kostet nichts, versteht aber nur getippten Text.",
    entscheidet: "Der Code entscheidet allein über feste Regeln; es läuft kein Modell." },
];
export const methodeKurz = (harness: string | null | undefined) => METHODEN.find((m) => m.key === harness)?.kurz ?? (harness === "extract" ? "Extraktion (ungeprüft)" : harness || "?");
/** Antwortformat, das der Harness „frei“ an den Prompt anhängt (Kopie aus core/triage_core/frei.py). */
export const FREI_FORMAT = `Antworte NUR als JSON:
{"wortlaut": was gesagt wurde (wörtlich), "kategorie": "rot|gelb|gruen|schwarz|offen" (offen = noch nicht sicher),
 "vorlaeufig": Kategorie bis zur Klärung, "fall": Name/Nummer des Falls aus den Instruktionen,
 "belege": [{"aussage": Befund, "zitat": wörtliches Zitat aus dem Gesagten}], "rueckfrage": nächste Frage oder ""}`;
export type PromptArt = "extract" | "direct" | "fallwahl" | "frei" | "kern";
/** Welche Prompt-Art zu einem Harness gehört. */
export const promptArt = (harness: string): PromptArt => (harness === "kern" ? "kern" : harness === "direct" ? "direct" : harness === "fallwahl" ? "fallwahl" : harness === "frei" ? "frei" : "extract");
/** Reihenfolge der Checkliste im Harness „fallwahl“. */
export const PUNKTE = ["gehfaehig", "kritische_blutung", "atmet", "atemfrequenz", "radialispuls", "befolgt"] as const;
/** Vorgeschlagene Standard-Architektur: „Kern v5 · Gemma-4 E4B (Vorschlag Nachtlauf)“. Alte Standard-Fallwahl: b9c22ff1-ff7c-45f8-929e-7b3b163a00bc */
export const STANDARD_CONFIG_ID = "303231c5-f1da-4f73-8952-fe102a50d3c7";
export const INPUT_MODES = [
  { key: "text", label: "text", hint: "getippter Text; Aufnahmen werden erst transkribiert und landen im Textfeld" },
  { key: "whisper", label: "whisper", hint: "Aufnahme → Whisper → Modell" },
  { key: "audio_native", label: "audio_native", hint: "Modell hört die Aufnahme selbst" },
] as const;
export const CHECKS = ["beleg", "bereich", "regel_abgleich", "konsistenz", "asymmetrie", "warnwort"] as const;
export const GPUS = ["L4", "L40S", "A100-80GB", "H100"] as const;
export const NOISES = [
  { key: "none", label: "ruhig" },
  { key: "stimmen", label: "Stimmen" },
  { key: "sirene", label: "Sirene" },
  { key: "strasse", label: "Straße / Verkehr" },
  { key: "wind", label: "Wind / Regen" },
  { key: "maschine", label: "Motor / Maschine" },
  { key: "funk", label: "Funkverkehr" },
];
export const MODEL_ALIASES = ["google/gemma-4-E4B-it", "medgemma-e4b", "medgemma-26b", "qwen3.5-2b", "qwen3.5-4b", "qwen3.5-0.8b"];

export interface Params {
  temperature?: number;
  samples?: number;
  max_tokens?: number;
  checks?: string[];
  background?: string;
  gpu?: string;
  vocab?: string;
  [k: string]: unknown;
}

export interface FeldRoh {
  wert: unknown;
  beleg?: string;
  sicher?: boolean;
}
export interface Check {
  feld: string;
  check: string;
  ergebnis: string;
  detail?: string;
}
export interface RunOutput {
  harness?: string;
  text?: string;
  transcript?: string;
  felder?: Record<string, unknown>;
  felder_roh?: Record<string, FeldRoh | null> | null;
  checks?: Check[];
  kategorie?: string | null;
  vorlaeufig?: string | null;
  moeglich?: string[];
  naechstes_feld?: string | null;
  frage?: string | null;
  /** Rückfrage auf Deutsch (wenn `frage` übersetzt ist). */
  frage_de?: string | null;
  /** Rückfrage auf Englisch (für die durchgehend englische Demo). */
  frage_en?: string | null;
  /** Erkannte Sprache des Sanitäters (Sprach-Layer, core/triage_core/sprache.py). */
  sprache?: { code: string; quelle: string; sicherheit: number; name: string } | null;
  transcript_quelle?: string;
  pfad?: string[];
  ms?: number;
  cost_usd?: number;
  llm_roh?: unknown[];
  fehler?: string;
  result_id?: string | null;
  // Harness „fallwahl“
  fall?: string | null;
  ziel_fall?: string | null;
  modell_fall?: string | null;
  faelle?: FallStatus[];
  checkliste?: Record<string, { wert: unknown; zitat?: string | null } | null>;
  state?: Record<string, unknown>;
  system_prompt?: string;
  /** Die tatsächlich gesendete Nutzer-Nachricht. */
  user_nachricht?: string;
  massnahmen?: string[];
  baum?: string;
  // Testläufe mit simuliertem Gespräch
  dialog?: DialogSchritt[];
  rueckfragen?: number;
  // Harness „kern“
  trace?: KernTrace | null;
  gefragte_felder?: string[];
  modellaufrufe?: number;
}
/** Ablaufspur eines kern-Schritts (core/triage_core/kern.py). */
export interface KernTrace {
  variante: string;
  llm: { zweck: string; feld?: string; system: string; user: string; schema?: unknown; antwort: string; ms?: number }[];
  extraktion?: Record<string, { zitat?: string; wert?: string; zahl?: number | null }>;
  pruefungen: { feld: string; schritt: string; ergebnis: "ok" | "verworfen"; detail: string; zitat?: string | null; wert?: unknown }[];
  zustand_vorher: Record<string, unknown>;
  uebernommen?: Record<string, unknown>;
  zustand?: Record<string, unknown>;
  pfad?: { feld: string | null; frage: string; wert: unknown; ergebnis: "weiter" | "stopp" | "unbekannt"; regel: string; kategorie: string | null }[];
  moeglich?: string[];
  entscheidung?: string | null;
  fragewahl?: { feld: string; erwartet_offen: number; je_antwort: Record<string, string[]>; nuetzlich: boolean; uebersprungen: boolean; rang: number | null }[];
  frage?: string | null;
  gefragte_felder?: string[];
}
/** Texte der Methode kern (alle überschreibbar über params.kern_texte). */
export interface KernTexte {
  extraktion: string; extra_stridor: string; extra_puls_streng: string; verify: string; verify_sammel: string;
  positiv: Record<string, string>; positiv_puls_streng: string; negativ: Record<string, string>;
  frage: Record<string, [string, string]>; kurz: Record<string, string>; sammel_einleitung: string;
}
export interface Bedingung { punkt: string; soll: boolean | string; ist?: unknown; status: "ok" | "offen" | "widerspricht" }
export interface FallStatus { id: string; kategorie: string; status: "erfuellt" | "moeglich" | "ausgeschlossen"; bedingungen: Bedingung[]; massnahme?: string | null }
export interface DialogSchritt { trace?: KernTrace | null; felder?: Record<string, unknown> | null; sim_felder?: string[]; sanitaeter: string; /** Gesprochene Testsets: Text, der vertont wurde (sanitaeter = Whisper-Transkript). */ vorlage?: string | null; /** Storage-Pfade des Audios, das in diesem Schritt abgespielt wurde. */ audio?: string[]; app_frage?: string | null; kategorie?: string | null; vorlaeufig?: string | null; verworfen?: string[]; hinweis?: string; cost_usd?: number }
export interface FaelleWissen {
  version?: string;
  hinweis?: string;
  punkte: Record<string, { typ: string; text: string; frage: string; nachhaken?: string }>;
  reihenfolge: string[];
  faelle: { id: string; kategorie: string; wenn: Record<string, boolean | string>; massnahme?: string }[];
}

export interface SessionConfig {
  config_id?: string | null;
  model: string;
  harness: string;
  input_mode: string;
  prompt_id: string | null;
  params: Params;
  compare?: string[];
}
export interface CompareTurn {
  config_id: string;
  name: string;
  output?: RunOutput | null;
  error?: string | null;
  result_id?: string | null;
}
export interface Turn {
  at: string;
  text: string;
  audio_path?: string | null;
  duration_s?: number | null;
  output?: RunOutput | null;
  error?: string | null;
  result_id?: string | null;
  compare?: CompareTurn[];
}

export interface Profile { id: string; email: string | null; name: string | null; role: string; daily_budget_usd: number; created_at?: string }
export interface Prompt { id: string; name: string; kind: PromptArt; version: number; body: string; notes: string | null; created_by: string | null; created_at: string }
export interface Config { id: string; name: string; model: string; harness: string; input_mode: string; prompt_id: string | null; params: Params; archived: boolean; created_by: string | null; created_at: string }
export interface Testset { protokoll?: string; id: string; name: string; description: string | null; created_by: string | null; created_at: string }
export interface Recording { id: string; case_id: string | null; audio_path: string; duration_s: number | null; noise: string | null; transcript: string | null; created_by: string | null; created_at: string }
export interface Case { meta?: { id?: string; sprache?: string; familie?: string; antworten?: Record<string, string>; reveal?: Record<string, string>; falle?: string; stil?: string; antworten_audio?: Record<string, string>; laut?: { szene?: string; snr_db?: number; hall?: boolean } | null } | null; id: string; testset_id: string; text: string; expected_category: Kategorie; expected_fields: Record<string, unknown> | null; source: string | null; tags: string[]; created_by: string | null; created_at: string; recordings?: Recording[] }
export interface Metrics {
  n?: number; genauigkeit?: number; untertriage?: number; uebertriage?: number; rot_verpasst?: number; rot_gesamt?: number;
  offen_mit_rueckfrage?: number; ms_median?: number; rueckfragen_pro_fall?: number; matrix?: Record<string, Record<string, number>>; fehler?: number;
}
export interface Run { id: string; config_id: string; testset_id: string; use_audio: boolean; status: "queued" | "running" | "done" | "failed" | "cancelled"; metrics: Metrics | null; error: string | null; cost_usd: number | null; created_by: string | null; created_at: string; finished_at: string | null; label?: string | null; stichprobe?: number | null; dialog_mode?: string | null; instructions?: string | null; background?: string | null }
export interface Result { id: string; run_id: string | null; config_id: string | null; case_id: string | null; recording_id: string | null; input_text: string | null; transcript: string | null; output: RunOutput; category: string | null; provisional: string | null; expected_category: string | null; correct: boolean | null; latency_ms: number | null; human_verdict: "richtig" | "falsch" | null; human_note: string | null; created_at: string }
export interface Review { id: string; target_type: "result" | "run" | "compare" | "chat"; target_ids: string[]; question: string | null; status: "pending" | "working" | "done" | "failed"; answer: string | null; verdict: unknown; thread_id: string | null; title: string | null; requested_by: string | null; created_at: string; finished_at: string | null }
export interface Session { id: string; title: string; config: SessionConfig; instructions: string | null; background: string | null; state: Record<string, unknown>; turns: Turn[]; expected_category: string | null; saved_case_id: string | null; created_by: string | null; created_at: string; updated_at: string }
export interface Model { id: string; repo: string; label: string | null; gpu: string | null; params_b: number | null; notes: string | null }

/** Fall-Tabelle als Text, so wie das Backend sie an den Prompt anhängt (faelle_tabelle in core/triage_core/fallwahl.py). */
export function faelleTabelle(w: FaelleWissen): string {
  const zeilen = w.faelle.map((c) => `- ${c.id}: ` + Object.entries(c.wenn).map(([p, soll]) => {
    const t = w.punkte[p]?.text ?? p;
    return typeof soll === "string" ? `${t} ${soll}` : soll ? t : `NICHT ${t}`;
  }).join(" · "));
  return "Fälle:\n" + zeilen.join("\n") + "\n\nPunkte (Namen für 'belege'): " + w.reihenfolge.join(", ");
}

const stabil = (v: unknown): string => (v && typeof v === "object" && !Array.isArray(v)
  ? "{" + Object.keys(v as object).sort().map((k) => JSON.stringify(k) + ":" + stabil((v as Record<string, unknown>)[k])).join(",") + "}"
  : JSON.stringify(v ?? null));
/** Entspricht eine gespeicherte Konfiguration genau dieser Kombination aus Modell, Methode, Eingabe, Prompt und Parametern? */
export const gleicheConfig = (k: Config, c: SessionConfig) =>
  k.model === c.model && k.harness === c.harness && k.input_mode === c.input_mode && (k.prompt_id ?? null) === (c.prompt_id ?? null) && stabil(k.params ?? {}) === stabil(c.params ?? {});

/** Grobe Erkennung wie im Backend: Enthalten die Instruktionen einen JSON-Block mit „punkte“ und „faelle“, gilt dieser Baum. */
export function eigenerBaum(instructions: string): FaelleWissen | null {
  const kandidaten: string[] = [];
  for (const m of instructions.matchAll(/```(?:json)?\s*([\s\S]*?)```/g)) kandidaten.push(m[1]);
  const a = instructions.indexOf("{"), b = instructions.lastIndexOf("}");
  if (a >= 0 && b > a) kandidaten.push(instructions.slice(a, b + 1));
  for (const k of kandidaten) {
    try {
      const j = JSON.parse(k);
      if (j && typeof j.punkte === "object" && !Array.isArray(j.punkte) && Array.isArray(j.faelle) && j.faelle.length
        && j.faelle.every((f: unknown) => !!f && typeof (f as { wenn?: unknown }).wenn === "object")) {
        return { ...j, reihenfolge: Array.isArray(j.reihenfolge) ? j.reihenfolge : Object.keys(j.punkte) } as FaelleWissen;
      }
    } catch { /* kein gültiges JSON */ }
  }
  return null;
}
/** Die eingebaute Fall-Tabelle als Startpunkt für einen eigenen Baum in den Instruktionen. */
export const baumVorlage = (w: FaelleWissen) =>
  "Eigener Baum (JSON). Punkte und Fälle anpassen – der Code entscheidet danach:\n```json\n" + JSON.stringify({ punkte: w.punkte, reihenfolge: w.reihenfolge, faelle: w.faelle }, null, 2) + "\n```";

/** Baseline = das Modell pur (direct) bzw. ohne Modell die festen Regeln (regex): keine Instruktionen, kein Baum. */
export const istBaseline = (harness: string | null | undefined) => harness === "direct" || harness === "regex";
/** Kann das Modell Aufnahmen selbst hören? MedGemma E4B und Qwen3.5 ja, das große MedGemma (26B/27B) nein; Unbekannte: vermutlich nicht. */
export function hatAudio(model: string | null | undefined): boolean | null {
  const m = (model ?? "").toLowerCase();
  if (!m || m === "none") return false;
  if (/e4b|e2b|qwen3\.5|gemma-3n|omni|audio/.test(m)) return true;
  if (/26b|27b/.test(m)) return false;
  return null;
}
const MODELL_NAME: Record<string, string> = { "google/gemma-4-E4B-it": "Gemma-4 E4B", "gemma-4-e4b": "Gemma-4 E4B", "google/gemma-4-E2B-it": "Gemma-4 E2B", "medgemma-e4b": "MedGemma E4B", "medgemma-26b": "MedGemma 26B", "qwen3.5-2b": "Qwen3.5 2B", "qwen3.5-4b": "Qwen3.5 4B", "qwen3.5-0.8b": "Qwen3.5 0.8B", none: "Kein Modell" };
export const modellName = (model: string | null | undefined) => (!model ? "?" : MODELL_NAME[model] ?? model.split("/").pop() ?? model);
/** Zuschaltbare Bausteine (jeweils eine Methode); ohne Baustein läuft die Baseline. */
export const BAUSTEINE: { key: string; titel: string; text: string; aendert: string }[] = [
  { key: "frei", titel: "Instruktionen & Hintergrund",
    text: "Euer Wissen (Sichtungsbaum, Regeln, Rückfragen) kommt als Text dazu. Das Modell entscheidet und fragt selbst nach.",
    aendert: "Prompt: + eure Instruktionen, + Hintergrund, + festes Antwortformat mit Zitaten. Entscheidung: Modell; der Code verwirft nur falsche Zitate." },
  { key: "fallwahl", titel: "Baum, Code entscheidet",
    text: "Eingebauter mSTaRT-Baum oder euer eigener Baum (JSON in den Instruktionen). Das Modell belegt nur Befunde mit Zitaten.",
    aendert: "Prompt: + Fall-Tabelle, + Instruktionen. Entscheidung und Rückfragen: der Code, streng nach dem Baum." },
  { key: "extract_checked", titel: "Felder-Extraktion + Prüfungen",
    text: "Das Modell füllt feste mSTaRT-Felder aus; der Code prüft sie mehrfach gegen (Beleg, Wertebereich, Regelabgleich).",
    aendert: "Prompt: Felder als JSON-Schema, + Instruktionen. Entscheidung: der Code über den eingebauten mSTaRT-Baum." },
];
/** Kurzzeile der aktiven Kombination, z. B. „Fallwahl (eigener Baum) · Audio direkt“ bzw. „Baseline“. */
export function bausteinText(harness: string | null | undefined, inputMode?: string | null, instructions?: string | null): string {
  const teil = harness === "direct" ? "Baseline" : harness === "regex" ? "Baseline (nur Regeln)" : harness === "frei" ? "Instruktionen"
    : harness === "fallwahl" ? `Baum (${instructions != null && eigenerBaum(instructions) ? "eigener Baum" : instructions != null ? "eingebauter mSTaRT" : "Code entscheidet"})`
    : harness === "extract_checked" ? "Felder-Extraktion + Prüfungen" : harness === "extract" ? "Felder-Extraktion" : harness || "?";
  const audio = harness === "regex" ? "" : inputMode === "audio_native" ? " · Audio direkt" : inputMode === "whisper" ? " · Whisper" : "";
  return teil + audio;
}

/** Antwort von /api/vorlagen: alles, was das Backend standardmäßig ans Modell schickt (core/triage_core/vorlagen.py). */
export interface Vorlagen {
  kern?: { texte: KernTexte; params: Record<string, unknown> };
  standard: { fallwahl: { system: string; user: string }; frei: { system: string; user: string }; sim: string };
  platzhalter: { system: string[]; user: string[]; sim: string[] };
  frei_format: string; frei_schema: unknown; fallwahl_tabelle: string; fallwahl_schema: unknown;
}
/** Platzhalter einsetzen wie `fuellen` im Backend (einfaches Ersetzen, JSON-Klammern bleiben erlaubt). */
export function fuelle(vorlage: string, werte: Record<string, string>): string {
  let out = vorlage;
  for (const [k, v] of Object.entries(werte)) out = out.split("{" + k + "}").join(v);
  return out;
}
/** Ausgangstext für die Systemvorlage einer Methode. Für Methoden ohne eigene Standard-Vorlage: Grundprompt, Instruktionen, Hintergrund. */
export function systemStandard(harness: string, v: Vorlagen): string {
  if (harness === "frei") return v.standard.frei.system;
  if (harness === "fallwahl") return v.standard.fallwahl.system;
  return v.standard.frei.system.replace(/\s*\{format\}\s*$/, "");
}
/** Zusätze an der Zeile „Bausteine“: was an einer gespeicherten Kombination vom Standard abweicht. */
export function paramMarken(params: Params | null | undefined): string[] {
  const p = params ?? {};
  return [
    typeof p.system_vorlage === "string" || typeof p.user_vorlage === "string" ? "Vorlage geändert" : null,
    typeof p.format === "string" ? "Format geändert" : null,
    p.schema_erzwingen === false ? "ohne Schema-Zwang" : null,
    typeof p.sim_prompt === "string" ? "Sanitäter-Prompt geändert" : null,
  ].filter((x): x is string => !!x);
}

/** Systemvorlage aus selbst geschriebenen Blöcken: a–e mit Leerzeile verbunden, leere weggelassen, keine Überschriften. null = nichts selbst geschrieben (Standard des Backends). */
export function ausBloecken(t: { a: boolean; b: boolean; c: boolean; d: string; e: boolean }): string | null {
  if (!t.a && !t.b && !t.c && !t.d.trim()) return null;
  return [t.a ? "{grundprompt}" : "", t.b ? "{instruktionen}" : "", t.c ? "{hintergrund}" : "", t.d.trim(), t.e ? "{format}" : ""].filter(Boolean).join("\n\n");
}
export const BEISPIEL_INSTRUKTIONEN = "Zitate immer wörtlich und so kurz wie möglich.\nFrage immer nur nach einem Befund auf einmal.\nIm Zweifel die dringlichere Kategorie wählen.";
export const BEISPIEL_LAGE = "Busunfall auf der A9 bei Regen, etwa 30 Verletzte, zwei Rettungswagen vor Ort.";
