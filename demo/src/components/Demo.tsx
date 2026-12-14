"use client";

import { GEHEN_LOCKER } from "@/lib/kernTexte";
import { useCallback, useEffect, useRef, useState, useSyncExternalStore } from "react";
import { dauer } from "@/lib/format";
import { PUNKTE, type RunOutput, type SessionConfig } from "@/lib/types";
import { STANDARD } from "@/lib/config";
import { useRecorder, type Aufnahme } from "./recorder";
import { api } from "@/lib/api";

/* Die Demo-Bühne für den Pitch: dieselbe Pipeline wie im Labor (/api/run mit der Standard-Konfiguration),
   gezeigt als iPhone-App. Aufbau und Optik folgen den Bildschirmen von triage-app-ios
   (Start → Ersteinschätzung → Regelwerk → Einsatz → Sprech-Bildschirm).
   Die Oberfläche ist durchgehend englisch; nur die Rückfragen kommen in der gesprochenen Sprache. */

type Kat = "rot" | "gelb" | "gruen" | "schwarz";
const KATS: Kat[] = ["rot", "gelb", "gruen", "schwarz"];
const FARBE: Record<Kat, { k: string; s: string }> = {
  rot: { k: "var(--rot)", s: "#fff" },
  gelb: { k: "var(--gelb)", s: "#000" },
  gruen: { k: "var(--gruen)", s: "#fff" },
  schwarz: { k: "var(--schwarz)", s: "#fff" },
};
const KAT_NAME: Record<string, string> = { rot: "Red", gelb: "Yellow", gruen: "Green", schwarz: "Black" };
const KAT_SUB: Record<string, string> = { rot: "Immediate", gelb: "Delayed", gruen: "Minor", schwarz: "No signs of life" };
const FELD: Record<string, string> = {
  gehfaehig: "can walk unaided", kritische_blutung: "severe, life-threatening bleeding", atmet: "breathing",
  atemfrequenz: "respiratory rate per minute", radialispuls: "radial pulse palpable", rekap_sek: "capillary refill",
  befolgt: "follows commands", stridor: "stridor",
};

type Antwort = "ja" | "nein" | "unklar";
const ANTWORT: Record<Antwort, string> = { ja: "Yes", nein: "No", unklar: "Unclear" };
const GEFAHREN = [
  { id: "brand", name: "Fire / explosion", glyph: "M12 3c1 3.5 4.5 5 4.5 9.5a4.5 4.5 0 0 1-9 0c0-1.8.8-3 1.8-4 .2 1.5 1 2.3 1.7 2.5C10.5 8.5 10.8 5.5 12 3z" },
  { id: "einsturz", name: "Collapse", glyph: "M5 20V8l7-4 7 4v12M9 20v-5h6v5M9 10.5h.01M12 10.5h.01M15 10.5h.01" },
  { id: "strom", name: "Electricity", glyph: "M13 3L6 13.5h5L10 21l8-11h-5.5z" },
  { id: "verkehr", name: "Traffic", glyph: "M4 16v-3.5l2-5h12l2 5V16M4 16h16M4 16v2.5M20 16v2.5M7 13h.01M17 13h.01" },
  { id: "wasser", name: "Water", glyph: "M3 9c2-2 4-2 6 0s4 2 6 0 4-2 6 0M3 14c2-2 4-2 6 0s4 2 6 0 4-2 6 0M3 19c2-2 4-2 6 0s4 2 6 0 4-2 6 0" },
] as const;
/** Ersteinschätzung vor der Sichtung (triage-app-ios: Weiche 1 Anschlag/Gewalt, Weiche 2 CBRN). */
interface Lage { anschlag: Antwort | null; cbrn: Antwort | null; gefahren: string[] }
const LEERE_LAGE: Lage = { anschlag: null, cbrn: null, gefahren: [] };
const besonders = (a: Antwort | null) => a === "ja" || a === "unklar";
const WEICHEN = [
  {
    feld: "anschlag", frage: "Attack / violence?", name: "Attack / violence", infoTitel: "Attack / violence",
    zeichen: ["Shots, explosion, perpetrator on site", "Gunshot, stab or blast injuries", "Police report a life-threatening situation"],
    massnahmen: ["Do not enter the danger zone", "Triage only after rescue by police", "Have police secure the collection point", "A second attack is possible"],
  },
  {
    feld: "cbrn", frage: "CBRN hazard?", name: "CBRN hazard", infoTitel: "Chemical, biological, radiological and nuclear hazard",
    zeichen: ["3 or more casualties close together with no visible cause", "Unusual smell, mist, liquids", "Dead or missing animals and insects", "Own symptoms: nausea, blurred vision, dizziness"],
    massnahmen: ["At least 50 m distance, wind at your back", "Rescue from the danger zone by the fire service", "Decontamination before further treatment", "(unless the antidote is more urgent)"],
  },
] as const;

/** Was von einer Antwort für die Anzeige gebraucht wird (ohne Prompts und Spuren, damit der Speicher klein bleibt). */
interface Zug {
  eingabe: string;
  frage: string | null;
  frage_en: string | null;
  sprache: string | null;
  kategorie: string | null;
  vorlaeufig: string | null;
  fragt: string[];
  /** Befunde, die gehört, aber nicht übernommen wurden, mit dem Grund (Name der Prüfung in kern). */
  verworfen: { feld: string; grund: string }[];
}
interface Patient {
  id: string;
  nr: number;
  zuege: Zug[];
  state: Record<string, unknown>;
  zitate: Record<string, string>;
  kategorie: string | null;
  start: number | null;
  sekunden: number | null;
}

/** Sprachen, die sich vorab festlegen lassen (Rückfragen liegen in allen vor). Ohne Wahl erkennt das Backend die Sprache. */
const SPRACHEN: [string, string][] = [["en", "English"], ["de", "German"], ["es", "Spanish"], ["fr", "French"], ["it", "Italian"], ["pt", "Portuguese"], ["pl", "Polish"], ["tr", "Turkish"], ["uk", "Ukrainian"], ["ru", "Russian"], ["ar", "Arabic"], ["fa", "Persian"]];
/** Warum ein gehörter Befund nicht übernommen wurde (Prüfung in kern → Satz für die Anzeige). */
const GRUND: Record<string, string> = {
  konsistenz: "conflicts with a critical finding, so the app asks once more to be sure",
  gegencheck: "the wording was not clear enough, please say it again",
  kurzantwort: "a one-word answer to a question that was not asked",
  beleg: "could not be verified in what was said",
};
/** Bestätigte Befunde aus dem Zustand eines Patienten. kern legt sie unter state.felder ab (daneben stehen Sprache
    und gestellte Fragen); ältere Methoden liefern die Befunde direkt im Zustand. */
const befunde = (state: Record<string, unknown>): Record<string, unknown> => {
  const f = state?.felder;
  return f && typeof f === "object" && !Array.isArray(f) ? (f as Record<string, unknown>) : state ?? {};
};
const MIKRO_FEHLER = (e: string) => (e.includes("zu kurz") ? "The recording was too short. Hold the button while you speak." : e.includes("verweigert") ? "Microphone access denied. Allow it in the browser's site settings." : "Microphone not available.");
const lies = <V,>(k: string, d: V): V => { try { const v = localStorage.getItem(k); return v == null ? d : (JSON.parse(v) as V); } catch { return d; } };
const merke = (k: string, v: unknown) => { try { localStorage.setItem(k, JSON.stringify(v)); } catch { /* nur Komfort */ } };
const istKat = (k: string | null | undefined): k is Kat => !!k && (KATS as string[]).includes(k);
const uhrzeit = (d = new Date()) => d.toLocaleTimeString("de-DE", { hour: "numeric", minute: "2-digit" });
const neuerPatient = (nr: number): Patient => ({ id: crypto.randomUUID(), nr, zuege: [], state: {}, zitate: {}, kategorie: null, start: null, sekunden: null });
const sekunden = (s: number) => `${s < 10 ? s.toFixed(1) : Math.round(s)} s`;
const sprachName = (code: string | null) => { if (!code) return ""; try { return new Intl.DisplayNames(["en"], { type: "language" }).of(code) ?? code; } catch { return code; } };

function masse() {
  const b = window.innerWidth, h = window.innerHeight;
  return { nackt: b < 560, s: Math.max(0.45, Math.min(1.2, (h - 72) / 904, (b - 32) / 432)) };
}

const noop = () => () => {};
/** Erst im Browser zeichnen: die Bühne hängt an Fenstergröße, Uhrzeit und gespeichertem Stand. */
export function Demo() {
  const imBrowser = useSyncExternalStore(noop, () => true, () => false);
  return imBrowser ? <Buehne /> : <div className="nd-buehne" />;
}

function Buehne() {
  const rec = useRecorder({ halten: true, sauber: true, nachlauf: 250 });
  const [m, setM] = useState(masse);
  const [jetzt, setJetzt] = useState(() => Date.now());
  const [cfg, setCfg] = useState<SessionConfig | null>(null);
  const [ladeFehler, setLadeFehler] = useState(false);
  const [patienten, setPatienten] = useState<Patient[]>(() => lies<Patient[]>("demo.patienten", []));
  const [lage, setLageRoh] = useState<Lage | null>(() => lies<Lage | null>("demo.einsatz", null));
  const [ansicht, setAnsicht] = useState<"start" | "einsatz" | "sichtung">(() => (lies<Lage | null>("demo.einsatz", null) ? "einsatz" : "start"));
  const [sheet, setSheet] = useState<null | "lage" | "regelwerk">(null);
  const [entwurf, setEntwurf] = useState<Lage>(LEERE_LAGE);
  const [info, setInfo] = useState<string | null>(null);
  const [bannerOffen, setBannerOffen] = useState(false);
  const [menue, setMenue] = useState(false);
  const [ordnung, setOrdnung] = useState<"gruppe" | "kategorie">("gruppe");
  const [suche, setSuche] = useState("");
  const [befundeOffen, setBefundeOffen] = useState(true);
  const [aktivId, setAktivId] = useState<string | null>(null);
  const [running, setRunning] = useState(false);
  const [laufSek, setLaufSek] = useState(0);
  const [wartend, setWartend] = useState<string | null>(null);
  const [fehler, setFehler] = useState<string | null>(null);
  const [tippen, setTippen] = useState(false);
  const [text, setText] = useState("");
  const [appOffen, setAppOffen] = useState(false);
  const [splash, setSplash] = useState<"an" | "aus" | null>(null);
  // Vorab gewählte Sprache (null = automatisch erkennen); in ihr wird transkribiert und nachgefragt.
  const [sprache, setSpracheRoh] = useState<string | null>(() => lies<string | null>("demo.sprache", null));
  const [sprachWahl, setSprachWahl] = useState(false);

  const aktiv = patienten.find((p) => p.id === aktivId) ?? null;
  const offen = ansicht === "sichtung";
  const stand = useRef({ patienten, aktivId, offen, running, cfg, appOffen, lage, ansicht, sprache });
  useEffect(() => { stand.current = { patienten, aktivId, offen, running, cfg, appOffen, lage, ansicht, sprache }; });
  const generation = useRef(0);
  const rollen = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const gr = () => setM(masse());
    const takt = setInterval(() => setJetzt(Date.now()), 1000);
    window.addEventListener("resize", gr);
    return () => { window.removeEventListener("resize", gr); clearInterval(takt); };
  }, []);

  // geh_konsistenz aus: Ein klar gesagtes und vom Gegencheck bestätigtes „kann gehen“ gilt, auch neben einem
  // Alarmbefund. Mit der Regel fragt kern in dem Fall noch einmal nach dem Gehen (im Lab bleibt sie an).
  // Konfiguration: Standard „Kern v5“, per ?config=<id> austauschbar. Die Demo ist englisch: lässt sich die
  // Sprache einer Äußerung nicht bestimmen, kommt die Rückfrage auf Englisch.
  // Lokale Fassung: die Standard-Konfiguration „Kern v5“ liegt im Repo (src/lib/config.ts), keine Datenbank nötig.
  useEffect(() => {
    setCfg({ config_id: null, model: STANDARD.model, harness: STANDARD.harness, input_mode: STANDARD.input_mode, prompt_id: null, params: { ...STANDARD.params, sprache_standard: "en", ...GEHEN_LOCKER } });
  }, []);

  const speichere = (liste: Patient[]) => { stand.current.patienten = liste; setPatienten(liste); merke("demo.patienten", liste); };
  const setLage = (l: Lage | null) => { stand.current.lage = l; setLageRoh(l); merke("demo.einsatz", l); };
  const setSprache = (c: string | null) => { stand.current.sprache = c; setSpracheRoh(c); merke("demo.sprache", c); setSprachWahl(false); };

  const stoppe = useCallback(() => {
    generation.current++;
    rec.cancel();
   
    stand.current.running = false;
    setRunning(false); setWartend(null);
  }, [rec]);

  const oeffne = useCallback((id: string) => { setAktivId(id); setAnsicht("sichtung"); setFehler(null); setText(""); setTippen(false); setBefundeOffen(true); setMenue(false); setSprachWahl(false); rec.bereit(); }, [rec]);
  const zumEinsatz = useCallback(() => { rec.cancel(); rec.frei(); setMenue(false); setSprachWahl(false); setAnsicht("einsatz"); }, [rec]);

  /** Legt den nächsten Patienten an und öffnet sofort den Sprech-Bildschirm; eine laufende Antwort wird verworfen. */
  const naechster = useCallback(() => {
    stoppe();
    // Einen angelegten, aber unbenutzten Patienten weiterverwenden statt Nummern zu verbrauchen.
    const liste = stand.current.patienten;
    const frei = liste.find((p) => p.zuege.length === 0 && !p.kategorie);
    if (frei) { oeffne(frei.id); return; }
    const p = neuerPatient(liste.reduce((n, x) => Math.max(n, x.nr), 0) + 1);
    speichere([p, ...liste]);
    oeffne(p.id);
  }, [stoppe, oeffne]);

  const aendere = (id: string, f: (p: Patient) => Patient) => speichere(stand.current.patienten.map((p) => (p.id === id ? f(p) : p)));
  const starteUhr = (id: string) => aendere(id, (p) => (p.start == null ? { ...p, start: Date.now() } : p));

  const senden = useCallback(async (eingabe: string, aufnahme: Aufnahme | null) => {
    const { cfg: c, aktivId: id } = stand.current;
    const p = stand.current.patienten.find((x) => x.id === id);
    const satz = eingabe.trim();
    if (!c || !p || p.kategorie || stand.current.running || (!satz && !aufnahme)) return;
    const gen = generation.current;
    stand.current.running = true;
    starteUhr(p.id);
    setFehler(null); setRunning(true); setLaufSek(0); setText(""); setTippen(false);
    setWartend(satz || `Recording ${dauer(aufnahme?.duration ?? 0)}`);
   
    const t0 = Date.now();
    const tick = setInterval(() => setLaufSek((Date.now() - t0) / 1000), 500);
    try {
      const fd = new FormData();
      const fest = stand.current.sprache;
      fd.set("config", JSON.stringify(fest ? { ...c, params: { ...c.params, sprache: fest } } : c));
      fd.set("text", satz);
      // state trägt die Sprache des Patienten: der Sprach-Layer im Backend bleibt bei ihr, solange nichts klar dagegen spricht.
      fd.set("context", JSON.stringify({ state: p.state, instructions: "", background: "" }));
      if (aufnahme) fd.set("audio", aufnahme.blob, `aufnahme.${aufnahme.ext}`);
      const r = await api<RunOutput>("/api/run", fd);
      if (gen !== generation.current) return;
      if (!r.ok) { setFehler(r.error); if (satz) { setText(satz); setTippen(true); } return; }
      const out = r.data;
      if (out.fehler) setFehler(out.fehler);
      const felder = out.felder ?? {};
      const zitate = { ...p.zitate };
      for (const [k, v] of Object.entries(felder)) {
        const z = (out.felder_roh?.[k] as { zitat?: string; beleg?: string } | null | undefined);
        const zitat = (z?.zitat ?? z?.beleg ?? "").trim();
        if (v != null && zitat && (befunde(p.state)[k] !== v || !zitate[k])) zitate[k] = zitat;
      }
      const kat = istKat(out.kategorie) ? out.kategorie : null;
      const code = out.sprache?.code ?? null;
      const zug: Zug = {
        eingabe: out.text || out.transcript || satz,
        frage: out.frage ?? null, frage_en: out.frage_en ?? (code === "en" ? out.frage ?? null : null), sprache: code,
        kategorie: kat, vorlaeufig: out.vorlaeufig ?? null,
        fragt: out.gefragte_felder ?? (out.naechstes_feld ? [out.naechstes_feld] : []),
        // Je Befund der letzte Grund; was am Ende doch übernommen wurde, zählt nicht als verworfen.
        verworfen: Object.entries(Object.fromEntries((out.checks ?? []).filter((x) => x.ergebnis === "verworfen").map((x) => [x.feld, x.check])))
          .filter(([feld]) => befunde(out.state ?? {})[feld] == null && felder[feld] == null).map(([feld, grund]) => ({ feld, grund })),
      };
      aendere(p.id, (x) => ({
        ...x, zuege: [...x.zuege, zug], state: out.state ?? felder, zitate, kategorie: kat,
        sekunden: kat && x.start != null ? (Date.now() - x.start) / 1000 : x.sekunden,
      }));
    } finally {
      clearInterval(tick);
      if (gen === generation.current) { stand.current.running = false; setRunning(false); setWartend(null); }
    }
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const neuBeginnen = () => {
    if (!aktiv) return;
    stoppe(); setFehler(null); setText(""); setMenue(false);
    aendere(aktiv.id, (p) => ({ ...neuerPatient(p.nr), id: p.id }));
  };
  const einsatzBeenden = () => { stoppe(); rec.frei(); setAktivId(null); setMenue(false); setAnsicht("start"); speichere([]); setLage(null); };
  const neuerEinsatz = () => { setEntwurf(LEERE_LAGE); setInfo(null); setSheet("lage"); };
  const einsatzStarten = () => { stoppe(); setAktivId(null); speichere([]); setLage(entwurf); setBannerOffen(false); setSuche(""); setAnsicht("einsatz"); setSheet(null); };

  const zeiten = useRef<ReturnType<typeof setTimeout>[]>([]);
  const oeffneApp = useCallback(() => {
    if (stand.current.appOffen) return;
    zeiten.current.forEach(clearTimeout);
    setAppOffen(true); setSplash("an");
    zeiten.current = [setTimeout(() => setSplash("aus"), 2100), setTimeout(() => setSplash(null), 2650)];
    // Ohne laufenden Einsatz kommt die Ersteinschätzung einmal von selbst, gleich nach dem Start.
    if (!stand.current.lage) zeiten.current.push(setTimeout(() => { setEntwurf(LEERE_LAGE); setInfo(null); setSheet("lage"); }, 2500));
  }, []);
  const heim = useCallback(() => { rec.cancel(); rec.frei(); zeiten.current.forEach(clearTimeout); setSplash(null); setAppOffen(false); }, [rec]);
  /** Klick auf das Logo: alles von vorn. Patienten und Einsatz sind weg, das Telefon steht wieder auf dem Homescreen. */
  const vonVorn = () => {
    stoppe(); rec.frei(); zeiten.current.forEach(clearTimeout);
    setSplash(null); setAppOffen(false); setSheet(null); setInfo(null); setMenue(false); setSprachWahl(false); setBannerOffen(false);
    setAktivId(null); setAnsicht("start"); setFehler(null); setText(""); setTippen(false); setSuche(""); setEntwurf(LEERE_LAGE);
    speichere([]); setLage(null);
  };
  useEffect(() => () => zeiten.current.forEach(clearTimeout), []);

  // Aufnahmeknopf: gedrückt halten sendet beim Loslassen; kurzes Tippen startet, das nächste Tippen beendet.
  const druck = useRef<{ t: number; gestartet: boolean } | null>(null);
  const aufnahmeStart = () => { if (aktiv) starteUhr(aktiv.id); rec.start(); };
  const aufnahmeEnde = async () => { const a = await rec.stop(); if (a) senden("", a); };
  const runter = (e: React.PointerEvent<HTMLButtonElement>) => {
    if (running || e.button !== 0) return;
    e.currentTarget.setPointerCapture?.(e.pointerId);
    druck.current = { t: e.timeStamp, gestartet: !rec.aktiv };
    if (!rec.aktiv) aufnahmeStart();
  };
  const hoch = (e: React.PointerEvent) => {
    const d = druck.current;
    druck.current = null;
    if (d && (!d.gestartet || e.timeStamp - d.t > 550)) aufnahmeEnde();
  };
  const klick = (e: React.MouseEvent) => { if (e.detail !== 0 || running) return; if (rec.aktiv) aufnahmeEnde(); else aufnahmeStart(); };

  // Tastatur für die Bühne: Enter = App öffnen, Leertaste halten = sprechen, N = nächster Patient, Esc = zurück, F = Vollbild.
  const hk = useRef({ naechster, zumEinsatz, senden, oeffneApp, heim, start: rec.start, stop: rec.stop });
  useEffect(() => { hk.current = { naechster, zumEinsatz, senden, oeffneApp, heim, start: rec.start, stop: rec.stop }; });
  useEffect(() => {
    let gedrueckt = false;
    const imFeld = (e: KeyboardEvent) => !!(e.target as HTMLElement | null)?.closest("input, textarea");
    const down = (e: KeyboardEvent) => {
      if (e.metaKey || e.ctrlKey || e.altKey || imFeld(e)) return;
      const s = stand.current;
      const p = s.patienten.find((x) => x.id === s.aktivId);
      if (e.code === "Space") {
        e.preventDefault();
        if (e.repeat || gedrueckt || !s.appOffen || !s.offen || s.running || !p || p.kategorie) return;
        gedrueckt = true;
        if (p.start == null) speichere(s.patienten.map((x) => (x.id === p.id ? { ...x, start: Date.now() } : x)));
        hk.current.start();
      } else if (e.key === "Escape") { if (s.appOffen && s.offen) hk.current.zumEinsatz(); else if (s.appOffen) hk.current.heim(); }
      else if (e.key.toLowerCase() === "f") { if (document.fullscreenElement) document.exitFullscreen(); else document.documentElement.requestFullscreen?.().catch(() => {}); }
      else if (!s.appOffen) { if (e.key === "Enter") hk.current.oeffneApp(); }
      else if (s.lage && s.ansicht !== "start" && (e.key.toLowerCase() === "n" || (e.key === "Enter" && (!s.offen || !!p?.kategorie)))) { e.preventDefault(); hk.current.naechster(); }
    };
    const up = async (e: KeyboardEvent) => {
      if (e.code !== "Space" || !gedrueckt) return;
      e.preventDefault(); gedrueckt = false;
      const a = await hk.current.stop();
      if (a) hk.current.senden("", a);
    };
    window.addEventListener("keydown", down); window.addEventListener("keyup", up);
    return () => { window.removeEventListener("keydown", down); window.removeEventListener("keyup", up); };
  }, []);

  const letzter = aktiv?.zuege[aktiv.zuege.length - 1] ?? null;
  const kat = istKat(aktiv?.kategorie) ? aktiv.kategorie : null;
  const vorl = !kat && istKat(letzter?.vorlaeufig) ? letzter.vorlaeufig : null;
  useEffect(() => { rollen.current?.scrollTo({ top: 0, behavior: "smooth" }); }, [aktiv?.id, aktiv?.zuege.length, running]);

  const wert = (k: string, v: unknown) => (v === true ? "Yes" : v === false ? "No" : `${String(v)}${k === "atemfrequenz" ? " /min" : k === "rekap_sek" ? " s" : ""}`);
  const stand_b = aktiv ? befunde(aktiv.state) : {};
  const punkte = aktiv ? [...PUNKTE, ...Object.keys(stand_b).filter((k) => !k.startsWith("_") && k in FELD && !(PUNKTE as readonly string[]).includes(k) && stand_b[k] != null)] : [];
  const bekannt = aktiv ? punkte.filter((k) => stand_b[k] != null).length : 0;
  const zahl = (k: Kat) => patienten.filter((p) => p.kategorie === k).length;
  const offene = patienten.filter((p) => !p.kategorie).length;
  const inselAktiv = appOffen && offen && (rec.aktiv || running);
  const ebene = ansicht === "start" ? 0 : ansicht === "einsatz" ? 1 : 2;
  const wo = (i: number) => (i < ebene ? "vor" : i > ebene ? "nach" : "da");
  const beantwortet = !!entwurf.anschlag && !!entwurf.cbrn;
  const lageNamen = lage ? WEICHEN.filter((w) => besonders(lage[w.feld])).map((w) => (lage[w.feld] === "ja" ? w.name : `${w.name} unclear`)) : [];
  // Die Demo zeigt das Telefon: Fehlertexte der Schnittstelle (Server, Modell) erscheinen nicht, nur ein neutraler Satz.
  const anzeigeFehler = fehler || ladeFehler ? "That did not work. Please try again." : rec.err ? MIKRO_FEHLER(rec.err) : null;
  const naechsteNr = patienten.find((p) => p.zuege.length === 0 && !p.kategorie)?.nr ?? patienten.reduce((n, x) => Math.max(n, x.nr), 0) + 1;
  const q = suche.trim().toLowerCase();
  const gezeigt = patienten
    .filter((p) => !q || `${p.nr} patient ${p.nr} ${p.zuege.map((z) => z.eingabe).join(" ")}`.toLowerCase().includes(q))
    .sort((a, b) => (ordnung === "kategorie" ? (a.kategorie ? KATS.indexOf(a.kategorie as Kat) : 9) - (b.kategorie ? KATS.indexOf(b.kategorie as Kat) : 9) : 0) || b.nr - a.nr);
  const heute = new Date(jetzt);
  return (
    <main className="nd-buehne" data-nackt={m.nackt}>
      <button type="button" className="nd-marke" onClick={vonVorn} aria-label="Neora – start over" title="Start over">
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img src="/neora-logo.jpg" alt="" />neora
      </button>

      <div className="nd-platz" style={{ width: 426 * m.s, height: 898 * m.s }}>
        <div className="nd-geraet" style={{ transform: `scale(${m.s})` }}>
          <i className="nd-taste" data-s="l" style={{ top: 170, height: 32 }} /><i className="nd-taste" data-s="l" style={{ top: 232, height: 58 }} /><i className="nd-taste" data-s="l" style={{ top: 304, height: 58 }} /><i className="nd-taste" data-s="r" style={{ top: 268, height: 92 }} />
          <div className="nd-schirm" data-app={appOffen}>
            <div className="nd-insel" data-aktiv={inselAktiv} aria-hidden>
              <span className="nd-insel-l" data-art={rec.aktiv ? "hoert" : "denkt"}><i />{rec.aktiv ? dauer(rec.sek) : dauer(laufSek)}</span>
              <span className="nd-welle">{[0.5, 0.9, 0.65, 1, 0.7, 0.85, 0.45].map((f, i) => <b key={i} style={{ height: rec.aktiv ? 4 + rec.level * 16 * f : 4 }} />)}</span>
            </div>
            <div className="nd-status" aria-hidden>
              <span>{uhrzeit(heute)}</span>
              <span>
                <svg viewBox="0 0 19 13"><rect x="0" y="8.5" width="3.2" height="4.5" rx="1" /><rect x="5.2" y="6" width="3.2" height="7" rx="1" /><rect x="10.4" y="3.2" width="3.2" height="9.8" rx="1" /><rect x="15.6" y="0" width="3.2" height="13" rx="1" /></svg>
                <svg viewBox="0 0 27 13"><rect x="0.6" y="0.6" width="22.8" height="11.8" rx="3.6" fill="none" stroke="currentColor" strokeOpacity="0.4" strokeWidth="1.2" /><rect x="2.3" y="2.3" width="19.4" height="8.4" rx="2.1" /><path d="M25 4.4c.9.4 1.4 1.2 1.4 2.1s-.5 1.7-1.4 2.1z" fillOpacity="0.45" /></svg>
              </span>
            </div>

            {/* ---------- Homescreen ---------- */}
            <div className="nd-home" inert={appOffen}>
              <div className="nd-raster">
                {SYMBOLE.map((a) => (
                  <div key={a.name} className="nd-app-symbol">
                    <i style={{ background: a.bg, color: a.farbe ?? "#fff" }}>
                      {a.name === "Calendar" ? <span className="nd-kalender"><small>{heute.toLocaleDateString("en-US", { weekday: "short" })}</small>{heute.getDate()}</span> : <svg viewBox="0 0 24 24" aria-hidden>{a.glyph}</svg>}
                    </i>
                    <span>{a.name}</span>
                  </div>
                ))}
                <button type="button" className="nd-app-symbol" onClick={oeffneApp} aria-label="Neora">
                  {/* eslint-disable-next-line @next/next/no-img-element */}
                  <i><img src="/neora-logo.jpg" alt="" /></i>
                  <span>Neora</span>
                </button>
              </div>
              <div className="nd-dock">{DOCK.map((a) => <i key={a.name} style={{ background: a.bg, color: a.farbe ?? "#fff" }}><svg viewBox="0 0 24 24" aria-hidden>{a.glyph}</svg></i>)}</div>
              <div className="nd-heim" aria-hidden />
            </div>

            {/* ---------- App ---------- */}
            <div className="nd-app" inert={!appOffen}>
              {splash ? <div className="nd-splash" data-aus={splash === "aus"} aria-hidden><Logo /><b>neora</b></div> : null}

              <div className="nd-stapel" data-sheet={!!sheet}>
                {/* ---------- Start ---------- */}
                <section className="nd-ansicht" data-wo={wo(0)} inert={ebene !== 0 || !!sheet}>
                  <nav className="nd-nav"><span /><span /><span className="nd-glas"><Sym d="M12 15.2a3.2 3.2 0 1 0 0-6.4 3.2 3.2 0 0 0 0 6.4zM19 12l1.8-1.3-1.7-3-2.1.9-1.7-1-.3-2.3h-3.5l-.3 2.3-1.7 1-2.1-.9-1.7 3L6.5 12l-1.8 1.3 1.7 3 2.1-.9 1.7 1 .3 2.3H14l.3-2.3 1.7-1 2.1.9 1.7-3z" /></span></nav>
                  <h1 className="nd-gross">Triage</h1>
                  <div className="nd-rand"><button type="button" className="nd-haupt" onClick={neuerEinsatz}><Sym d="M12 5v14M5 12h14" dick />New incident</button></div>
                  <div className="nd-fuell" />
                  <button type="button" className="nd-heim" onClick={heim} aria-label="Home" />
                </section>

                {/* ---------- Einsatz ---------- */}
                <section className="nd-ansicht" data-wo={wo(1)} inert={ebene !== 1 || !!sheet}>
                  <nav className="nd-nav">
                    <button type="button" className="nd-glas" onClick={() => { setMenue(false); setAnsicht("start"); }} aria-label="Back"><Sym d="M14.5 5.5L8 12l6.5 6.5" dick /></button>
                    <h2>Incident<small>mSTaRT</small></h2>
                    <button type="button" className="nd-glas" onClick={() => setMenue(!menue)} aria-label="More" aria-expanded={menue}><Sym d="M7.5 12h.01M12 12h.01M16.5 12h.01" dick kreis /></button>
                    {menue && ebene === 1 ? <div className="nd-menue"><button type="button" onClick={einsatzBeenden}>End incident</button></div> : null}
                  </nav>
                  {lageNamen.length ? (
                    <button type="button" className="nd-banner" aria-expanded={bannerOffen} onClick={() => setBannerOffen(!bannerOffen)}>
                      <span><small><Warn />Special situation</small>{lageNamen.map((n) => <b key={n}>{n}</b>)}</span>
                      <Sym d={bannerOffen ? "M6 14.5l6-6 6 6" : "M6 9.5l6 6 6-6"} dick />
                      {bannerOffen ? (
                        <ul>
                          {lage && besonders(lage.anschlag) ? <li>Have police secure the collection point</li> : null}
                          {lage && besonders(lage.cbrn) ? <><li>Decontamination before further treatment (unless the antidote is more urgent)</li><li>Skin or mucous membrane reaction: at least YELLOW</li></> : null}
                        </ul>
                      ) : null}
                    </button>
                  ) : null}
                  <div className="nd-zaehler">
                    {KATS.map((k) => <div key={k} style={{ "--k": FARBE[k].k, "--s": FARBE[k].s } as React.CSSProperties}><b>{zahl(k)}</b><span>{KAT_NAME[k]}</span></div>)}
                    <div data-art="offen"><b>{offene}</b><span>Open</span></div>
                  </div>
                  <div className="nd-segment" role="group" aria-label="Order">
                    <button type="button" aria-pressed={ordnung === "gruppe"} onClick={() => setOrdnung("gruppe")}>By group</button>
                    <button type="button" aria-pressed={ordnung === "kategorie"} onClick={() => setOrdnung("kategorie")}>By category</button>
                  </div>
                  <div className="nd-rollen">
                    {patienten.length === 0 ? (
                      <div className="nd-leer">
                        <svg viewBox="0 0 48 40" aria-hidden><circle cx="19" cy="13" r="7.5" /><path d="M5 37c1-8.5 6.5-13 14-13s13 4.5 14 13z" /><text x="34" y="15" fontSize="17" fontWeight="700">?</text></svg>
                        <b>No patient yet</b>
                        <span>“+ Patient” creates patient 1 and opens the talk screen right away.</span>
                      </div>
                    ) : (
                      <div className="nd-zeilen">
                        {gezeigt.map((p) => {
                          const k = istKat(p.kategorie) ? p.kategorie : null;
                          return (
                            <button key={p.id} type="button" className="nd-zeile" onClick={() => oeffne(p.id)} style={k ? ({ "--k": FARBE[k].k, "--s": FARBE[k].s } as React.CSSProperties) : undefined}>
                              <i>{p.nr}</i>
                              <span><b>Patient {p.nr}</b><em>{p.zuege[0]?.eingabe || "Not triaged yet"}</em></span>
                              <u>{k ? <strong>{KAT_NAME[k]}</strong> : <strong data-offen>Open</strong>}{k && p.sekunden != null ? sekunden(p.sekunden) : ""}</u>
                              <Sym d="M9 5.5l6.5 6.5L9 18.5" dick />
                            </button>
                          );
                        })}
                        {gezeigt.length === 0 ? <p className="nd-nichts">No match.</p> : null}
                      </div>
                    )}
                  </div>
                  <footer className="nd-fuss">
                    <button type="button" className="nd-haupt" onClick={naechster}><Sym d="M12 5v14M5 12h14" dick />Patient {naechsteNr}</button>
                    <label className="nd-suche"><Sym d="M10.5 17a6.5 6.5 0 1 0 0-13 6.5 6.5 0 0 0 0 13zM15.5 15.5L20 20" dick /><input value={suche} onChange={(e) => setSuche(e.target.value)} placeholder="Number, note, group, what was said" aria-label="Search patients" /></label>
                    <button type="button" className="nd-heim" onClick={heim} aria-label="Home" />
                  </footer>
                </section>

                {/* ---------- Sprech-Bildschirm ---------- */}
                <section className="nd-ansicht" data-wo={wo(2)} inert={ebene !== 2}>
                  <nav className="nd-nav">
                    <button type="button" className="nd-glas" onClick={zumEinsatz} aria-label="Back"><Sym d="M14.5 5.5L8 12l6.5 6.5" dick /></button>
                    <h2>{aktiv ? `Patient ${aktiv.nr}` : ""}</h2>
                    <button type="button" className="nd-glas" onClick={() => setMenue(!menue)} aria-label="More" aria-expanded={menue}><Sym d="M7.5 12h.01M12 12h.01M16.5 12h.01" dick kreis /></button>
                    {menue && ebene === 2 ? <div className="nd-menue"><button type="button" onClick={neuBeginnen}>Start this patient again</button></div> : null}
                  </nav>

                  {aktiv ? (
                    <>
                      <div className="nd-rollen" ref={rollen}>
                        <div className="nd-inhalt" key={aktiv.id}>
                          {kat ? (
                            <div key="fest" className="nd-kat" data-art="fest" role="status" style={{ "--k": FARBE[kat].k, "--s": FARBE[kat].s } as React.CSSProperties}>
                              <div><div className="nd-kat-wort">{KAT_NAME[kat]}</div><p>{KAT_SUB[kat]}</p></div>
                              <div className="nd-kat-r">
                                <span className="nd-plakette" style={{ "--pb": FARBE[kat].s, "--ps": kat === "gelb" ? "#fff" : FARBE[kat].k } as React.CSSProperties}><Sym d="M5 12.5l4.5 4.5L19 7" dick />Final</span>
                                {aktiv.sekunden != null ? <span>{sekunden(aktiv.sekunden)}</span> : null}
                              </div>
                            </div>
                          ) : vorl ? (
                            <div key={vorl} className="nd-kat" data-art="vorl" role="status" style={{ "--k": FARBE[vorl].k } as React.CSSProperties}>
                              <div><div className="nd-kat-wort">{KAT_NAME[vorl]}</div><span className="nd-plakette">Provisional</span></div>
                              <p>Most dangerous category still possible. Information is missing.</p>
                            </div>
                          ) : null}

                          {/* Das Gesagte, darunter die Antwort der App */}
                          {(running && wartend) || letzter?.eingabe ? (
                            <div className="nd-gesagt" key={`g-${aktiv.zuege.length}-${running}`}>
                              <small>You said{!running && letzter?.sprache ? ` · ${sprachName(letzter.sprache)}` : ""}</small>
                              <p data-wartet={running}>{running ? wartend : letzter?.eingabe}</p>
                            </div>
                          ) : null}
                          {running ? (
                            <div className="nd-karte" data-art="frage" role="status">
                              <div className="nd-label">Checking against the protocol</div>
                              <span className="nd-punkte" aria-hidden><i /><i /><i /></span>
                            </div>
                          ) : kat ? null : letzter?.frage ? (
                            <div className="nd-karte" data-art="frage" key={aktiv.zuege.length}>
                              <div className="nd-label"><Sym d="M4 5.5h16v11H11l-4.5 3.5v-3.5H4z" />Follow-up question{letzter.sprache && letzter.sprache !== "en" ? ` · ${sprachName(letzter.sprache)}` : ""}</div>
                              <p className="nd-frage">{letzter.frage}</p>
                              {letzter.frage_en && letzter.frage_en !== letzter.frage ? <p>{letzter.frage_en}</p> : null}
                            </div>
                          ) : letzter && !letzter.eingabe ? (
                            <div className="nd-karte" data-art="hinweis">Nothing recognised. Please repeat.</div>
                          ) : null}

                          {anzeigeFehler ? <div className="nd-karte" data-art="fehler" role="alert">{anzeigeFehler}</div> : null}

                          {!running && !kat && letzter?.verworfen.length ? (
                            <div className="nd-karte" data-art="hinweis">
                              <b>Heard, but not adopted yet</b>
                              {letzter.verworfen.map((v) => <div key={v.feld}>{FELD[v.feld] ?? v.feld}: {GRUND[v.grund] ?? GRUND.beleg}</div>)}
                            </div>
                          ) : null}

                          <div className="nd-befunde">
                            <button type="button" onClick={() => setBefundeOffen(!befundeOffen)} aria-expanded={befundeOffen}>
                              <b>Findings</b><span>{bekannt} of {punkte.length}</span><Sym d={befundeOffen ? "M6 14.5l6-6 6 6" : "M6 9.5l6 6 6-6"} dick />
                            </button>
                            {befundeOffen ? (
                              <ul>
                                {punkte.map((k) => {
                                  const v = stand_b[k];
                                  const da = v != null;
                                  const dran = !da && !kat && !running && !!letzter?.fragt.includes(k);
                                  return (
                                    <li key={k} data-z={da ? "da" : dran ? "dran" : "offen"}>
                                      <i>{da ? <Sym d="M5 12.5l4.5 4.5L19 7" dick /> : null}</i>
                                      <span>{FELD[k] ?? k}</span>
                                      <strong>{da ? wert(k, v) : dran ? "asking" : ""}</strong>
                                      {da && aktiv.zitate[k] ? <q>{aktiv.zitate[k]}</q> : null}
                                    </li>
                                  );
                                })}
                              </ul>
                            ) : null}
                          </div>

                          {aktiv.zuege.length > 1 || (aktiv.zuege.length === 1 && kat) ? (
                            <div className="nd-verlauf">
                              <small>Conversation</small>
                              {aktiv.zuege.map((z, i) => (
                                <div key={i} style={{ display: "contents" }}>
                                  <p data-s="ich">{z.eingabe || "…"}</p>
                                  {z.kategorie ? <p data-s="app"><b>{KAT_NAME[z.kategorie] ?? z.kategorie}</b> · {KAT_SUB[z.kategorie]}</p> : z.frage ? <p data-s="app">{z.frage}</p> : null}
                                </div>
                              ))}
                            </div>
                          ) : null}
                        </div>
                      </div>

                      <footer className="nd-fuss" data-art="sprechen">
                        {tippen ? (
                          <form className="nd-tippen" onSubmit={(e) => { e.preventDefault(); senden(text, null); }}>
                            <input value={text} onChange={(e) => setText(e.target.value)} disabled={running || !!kat} placeholder="Type an answer" aria-label="Type an answer" autoFocus />
                            <button type="submit" disabled={running || !text.trim()} aria-label="Send"><Sym d="M12 19V5M6 11l6-6 6 6" dick /></button>
                          </form>
                        ) : null}
                        <div className="nd-werkzeug">
                          <button type="button" className="nd-sprache" aria-expanded={sprachWahl} onClick={() => setSprachWahl(!sprachWahl)} aria-label="Spoken language">
                            <Sym d="M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18zM3 12h18M12 3c2.5 2.6 3.7 5.6 3.7 9s-1.2 6.4-3.7 9c-2.5-2.6-3.7-5.6-3.7-9S9.5 5.6 12 3z" />{sprache ? SPRACHEN.find(([c]) => c === sprache)?.[1] ?? sprache : "Auto"}
                          </button>
                          <button type="button" className="nd-tastatur" aria-pressed={tippen} onClick={() => setTippen(!tippen)} aria-label="Keyboard">
                            <Sym d="M3 7.5h18v10H3zM6.5 11h.01M10 11h.01M13.5 11h.01M17 11h.01M8 14.5h8" />
                          </button>
                          {sprachWahl ? (
                            <div className="nd-sprachen" role="listbox" aria-label="Spoken language">
                              <button type="button" role="option" aria-selected={!sprache} onClick={() => setSprache(null)}>Auto-detect</button>
                              {SPRACHEN.map(([c, n]) => <button key={c} type="button" role="option" aria-selected={sprache === c} onClick={() => setSprache(c)}>{n}</button>)}
                            </div>
                          ) : null}
                        </div>
                        <div className="nd-aufnahme">
                          <button type="button" className="nd-neben" onClick={zumEinsatz}><Sym d="M9 7h11M9 12h11M9 17h11M4.5 7h.01M4.5 12h.01M4.5 17h.01" dick />Done</button>
                          <button type="button" className="nd-mikro" onPointerDown={runter} onPointerUp={hoch} onPointerCancel={hoch} onClick={klick} disabled={running || !cfg || !!kat}
                            aria-pressed={rec.aktiv} aria-label={rec.aktiv ? "Stop and send" : "Record"}
                            style={rec.aktiv ? { boxShadow: `0 0 0 ${4 + rec.level * 14}px color-mix(in srgb, var(--rot) 26%, transparent)` } : undefined}><i /></button>
                          <button type="button" className="nd-neben" onClick={naechster}><Sym d="M9.5 11a3.5 3.5 0 1 0 0-7 3.5 3.5 0 0 0 0 7zM3 20c.5-4 3-6 6.5-6 1.5 0 2.8.4 3.8 1.1M18 14v6M15 17h6" dick />Next</button>
                        </div>
                        <button type="button" className="nd-heim" onClick={heim} aria-label="Home" />
                      </footer>
                    </>
                  ) : null}
                </section>

                {/* ---------- Sheet: Ersteinschätzung und Regelwerk ---------- */}
                <div className="nd-sheet" data-offen={!!sheet} inert={!sheet}>
                  <section className="nd-ansicht" data-wo={sheet === "regelwerk" ? "vor" : "da"} inert={sheet !== "lage"}>
                    <nav className="nd-nav" data-art="sheet"><button type="button" className="nd-glas" data-breit onClick={() => setSheet(null)}>Cancel</button><h2>Initial assessment</h2></nav>
                    <div className="nd-rollen" onClick={() => setInfo(null)}>
                      <div className="nd-inhalt">
                        <div className="nd-schutz"><Sym d="M12 3l7.5 2.5V11c0 4.8-3.1 8-7.5 9.7C7.6 19 4.5 15.8 4.5 11V5.5zM12 3v17.7" />Own safety first</div>
                        {WEICHEN.map((w, i) => {
                          const a = entwurf[w.feld];
                          return (
                            <div key={w.feld} style={{ display: "contents" }}>
                              <div className="nd-weiche">
                                <div className="nd-weiche-kopf"><i>{i + 1}</i><b>{w.frage}</b>
                                  <button type="button" aria-label="Show warning signs" aria-expanded={info === w.feld} onClick={(e) => { e.stopPropagation(); setInfo(info === w.feld ? null : w.feld); }}><Sym d="M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18zM12 11v5.5M12 7.5h.01" /></button>
                                </div>
                                <div className="nd-wahl" role="group" aria-label={w.frage}>
                                  {(["ja", "nein", "unklar"] as const).map((x) => (
                                    <button key={x} type="button" aria-pressed={a === x} data-a={x} onClick={() => setEntwurf({ ...entwurf, [w.feld]: x })}>
                                      <i>{a === x ? <Sym d="M6 12.5l4 4L18 8" dick /> : null}</i>{ANTWORT[x]}
                                    </button>
                                  ))}
                                </div>
                                {info === w.feld ? (
                                  <div className="nd-popover" role="note">
                                    <b>{w.infoTitel}</b>
                                    {w.zeichen.map((z) => <p key={z}><Sym d="M2.5 12s3.5-6.5 9.5-6.5S21.5 12 21.5 12s-3.5 6.5-9.5 6.5S2.5 12 2.5 12zM12 14.8a2.8 2.8 0 1 0 0-5.6 2.8 2.8 0 0 0 0 5.6z" />{z}</p>)}
                                  </div>
                                ) : null}
                              </div>
                              {besonders(a) ? (
                                <div className="nd-alarm">
                                  <b><Warn />{a === "ja" ? w.name : `${w.name} not ruled out`}</b>
                                  <ul>{w.massnahmen.map((x) => <li key={x}>{x}</li>)}</ul>
                                </div>
                              ) : null}
                            </div>
                          );
                        })}
                        <h3 className="nd-abschnitt">Further hazards</h3>
                        <div className="nd-chips">
                          {GEFAHREN.map((g) => {
                            const an = entwurf.gefahren.includes(g.id);
                            return <button key={g.id} type="button" aria-pressed={an} onClick={() => setEntwurf({ ...entwurf, gefahren: an ? entwurf.gefahren.filter((x) => x !== g.id) : [...entwurf.gefahren, g.id] })}><Sym d={g.glyph} dick />{g.name}</button>;
                          })}
                        </div>
                        <p className="nd-quelle">Sources: PRIOR (BBK/DGKM), BBK consensus 2026, PRIOR-CBRN (BBK/DGKM), FwDV 500, HEIKAT, StMI Bavaria MAN-RL 2025</p>
                      </div>
                    </div>
                    <footer className="nd-fuss" data-art="sheet">
                      {!beantwortet ? <p className="nd-hinweis"><Sym d="M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18zM12 16V8.5M8.5 11.5L12 8l3.5 3.5" />Answer questions 1 and 2</p>
                        : besonders(entwurf.anschlag) || besonders(entwurf.cbrn) ? <p className="nd-freigabe"><Warn />Triage only after release</p> : null}
                      <button type="button" className="nd-haupt" disabled={!beantwortet} onClick={() => { setInfo(null); setSheet("regelwerk"); }}>Continue to protocol</button>
                      <div className="nd-heim" aria-hidden />
                    </footer>
                  </section>
                  <section className="nd-ansicht" data-wo={sheet === "regelwerk" ? "da" : "nach"} inert={sheet !== "regelwerk"}>
                    <nav className="nd-nav" data-art="sheet"><button type="button" className="nd-glas" onClick={() => setSheet("lage")} aria-label="Back"><Sym d="M14.5 5.5L8 12l6.5 6.5" dick /></button><h2>Choose protocol</h2><span /></nav>
                    <div className="nd-inhalt">
                      <p className="nd-erklaerung">The app asks follow-up questions and determines the category according to this protocol. It applies to the whole incident.</p>
                      <button type="button" className="nd-regelwerk" onClick={einsatzStarten}><span><b>mSTaRT</b><small>DACH</small></span><Sym d="M9 5.5l6.5 6.5L9 18.5" dick /></button>
                    </div>
                    <div className="nd-fuell" />
                    <div className="nd-heim" aria-hidden />
                  </section>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </main>
  );
}

/** Liniensymbol auf 24er-Raster. */
function Sym({ d, dick = false, kreis = false }: { d: string; dick?: boolean; kreis?: boolean }) {
  return (
    <svg className="nd-sym" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={dick ? 2.5 : 1.9} strokeLinecap="round" strokeLinejoin="round" aria-hidden>
      {kreis ? <circle cx="12" cy="12" r="9.5" strokeWidth="1.8" /> : null}
      <path d={d} />
    </svg>
  );
}
const Warn = () => <svg className="nd-sym" viewBox="0 0 24 24" aria-hidden><path fill="currentColor" d="M12 2.5 1.5 21h21zm-1 6.5h2v6h-2zm0 7.5h2v2h-2z" /></svg>;

/** Das Neora-Zeichen als Vektor, damit es sich beim App-Start zeichnen lässt (Vorlage: presi/assets/logo.jpg). */
function Logo() {
  return (
    <svg viewBox="150 250 740 500" aria-hidden>
      <defs>
        <linearGradient id="nd-verlauf-logo" gradientUnits="userSpaceOnUse" x1="190" y1="0" x2="730" y2="0">
          <stop offset="0.06" stopColor="#b0102e" /><stop offset="0.33" stopColor="#e8961e" /><stop offset="0.48" stopColor="#ffdd1e" /><stop offset="0.76" stopColor="#8aa83a" /><stop offset="0.93" stopColor="#1f6b45" />
        </linearGradient>
      </defs>
      <path className="nd-logo-linie" pathLength={1} d="M228 580H378L448 322L598 704L648 512H692" fill="none" stroke="url(#nd-verlauf-logo)" strokeWidth="76" strokeLinecap="round" strokeLinejoin="round" />
      <circle className="nd-logo-punkt" cx="796" cy="380" r="42" fill="#b0102e" />
      <circle className="nd-logo-punkt" cx="796" cy="512" r="42" fill="#ffdd1e" />
      <circle className="nd-logo-punkt" cx="796" cy="644" r="42" fill="#1f6b45" />
    </svg>
  );
}

/* Neutrale Platzhalter-Apps für den Homescreen: einfache Zeichen, keine fremden Marken. */
interface AppSymbol { name: string; bg: string; farbe?: string; glyph?: React.ReactNode }
const L = { fill: "none", stroke: "currentColor", strokeWidth: 1.9, strokeLinecap: "round", strokeLinejoin: "round" } as const;
const SYMBOLE: AppSymbol[] = [
  { name: "Calendar", bg: "#fff", farbe: "#111" },
  { name: "Clock", bg: "#111", glyph: <g {...L}><circle cx="12" cy="12" r="8.2" /><path d="M12 7.4V12l3 2" /></g> },
  { name: "Weather", bg: "linear-gradient(#3d8fe0,#7cc0f5)", glyph: <g {...L}><circle cx="8.5" cy="8.5" r="2.8" /><path d="M8 18h8.5a3.3 3.3 0 0 0 0-6.6 4.6 4.6 0 0 0-8.8 1.4A2.6 2.6 0 0 0 8 18z" fill="#fff" /></g> },
  { name: "Maps", bg: "linear-gradient(#58c49a,#2f9d76)", glyph: <g {...L}><path d="M12 20.5s-5.8-5.3-5.8-9.6a5.8 5.8 0 0 1 11.6 0c0 4.3-5.8 9.6-5.8 9.6z" /><circle cx="12" cy="10.8" r="2" /></g> },
  { name: "Camera", bg: "linear-gradient(#b9bcc2,#8b8f96)", glyph: <g {...L}><path d="M4 8.5h3.2L8.7 6.5h6.6l1.5 2H20v9.5H4z" /><circle cx="12" cy="13" r="3.1" /></g> },
  { name: "Notes", bg: "linear-gradient(#ffd84d 0 26%,#fff 26%)", farbe: "#9a9a9e", glyph: <g {...L}><path d="M6.5 11h11M6.5 14.5h11M6.5 18h7" /></g> },
  { name: "Music", bg: "linear-gradient(#ff5a6e,#f0304a)", glyph: <g {...L}><path d="M9.5 17V6.5l8-1.8V15" /><circle cx="7.5" cy="17" r="2" fill="#fff" /><circle cx="15.5" cy="15" r="2" fill="#fff" /></g> },
  { name: "Settings", bg: "linear-gradient(#a6a9af,#6f737a)", glyph: <path fill="#fff" fillRule="evenodd" d="M19.09 12.37L21.16 13.60L19.61 17.35L17.28 16.75L16.75 17.28L17.35 19.61L13.60 21.16L12.37 19.09L11.63 19.09L10.40 21.16L6.65 19.61L7.25 17.28L6.72 16.75L4.39 17.35L2.84 13.60L4.91 12.37L4.91 11.63L2.84 10.40L4.39 6.65L6.72 7.25L7.25 6.72L6.65 4.39L10.40 2.84L11.63 4.91L12.37 4.91L13.60 2.84L17.35 4.39L16.75 6.72L17.28 7.25L19.61 6.65L21.16 10.40L19.09 11.63ZM15 12a3 3 0 1 0 -6 0a3 3 0 1 0 6 0Z" /> },
];
const DOCK: AppSymbol[] = [
  { name: "Phone", bg: "linear-gradient(#63de75,#2fbf4b)", glyph: <path fill="#fff" d="M7.2 4h2.6l1.4 3.9-1.9 1.4a10.5 10.5 0 0 0 5.4 5.4l1.4-1.9 3.9 1.4v2.6a1.9 1.9 0 0 1-1.9 1.9A13.7 13.7 0 0 1 5.3 5.9 1.9 1.9 0 0 1 7.2 4z" /> },
  { name: "Browser", bg: "linear-gradient(#4aa3f5,#1f6fe0)", glyph: <g {...L}><circle cx="12" cy="12" r="8.2" /><path d="M15.3 8.7l-2 4.6-4.6 2 2-4.6z" fill="#fff" /></g> },
  { name: "Messages", bg: "linear-gradient(#63de75,#2fbf4b)", glyph: <path fill="#fff" d="M12 4.5c4.7 0 8.5 3.1 8.5 7s-3.8 7-8.5 7c-.9 0-1.8-.1-2.6-.3L5.5 20l.9-3.3c-1.8-1.3-2.9-3.1-2.9-5.2 0-3.9 3.8-7 8.5-7z" /> },
  { name: "Mail", bg: "linear-gradient(#5ab0ff,#1f7df0)", glyph: <g {...L}><rect x="3.5" y="6.5" width="17" height="11.5" rx="2" /><path d="M4 7.5l8 6 8-6" /></g> },
];
