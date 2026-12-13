"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { dauer } from "@/lib/format";

export interface Aufnahme { blob: Blob; duration: number; ext: string; mime: string }

const MIMES = ["audio/webm;codecs=opus", "audio/webm", "audio/mp4", "audio/ogg;codecs=opus"];

/** Mikrofonaufnahme mit MediaRecorder, Pegel (0–1) und Dauer.
    halten: Das Mikrofon bleibt zwischen den Aufnahmen offen (bereit() öffnet es vorab, frei() gibt es zurück) –
    so fehlt der Anfang des Satzes nicht. sauber: Rauschunterdrückung und Echounterdrückung des Browsers an.
    nachlauf: so viele Millisekunden wird nach dem Loslassen noch aufgenommen, damit das letzte Wort nicht abreißt. */
export function useRecorder(opt: { halten?: boolean; sauber?: boolean; nachlauf?: number } = {}) {
  const { halten = false, sauber = false, nachlauf = 0 } = opt;
  const [aktiv, setAktiv] = useState(false);
  const [level, setLevel] = useState(0);
  const [sek, setSek] = useState(0);
  const [err, setErr] = useState<string | null>(null);
  const rec = useRef<MediaRecorder | null>(null);
  const stream = useRef<MediaStream | null>(null);
  const ctx = useRef<AudioContext | null>(null);
  const raf = useRef(0);
  const t0 = useRef(0);
  const chunks = useRef<Blob[]>([]);
  const starting = useRef<Promise<boolean> | null>(null);

  const frei = useCallback(() => {
    stream.current?.getTracks().forEach((t) => t.stop());
    stream.current = null;
  }, []);
  const cleanup = useCallback(() => {
    cancelAnimationFrame(raf.current);
    if (!halten) frei();
    ctx.current?.close().catch(() => {});
    ctx.current = null;
    rec.current = null;
    setAktiv(false);
    setLevel(0);
  }, [halten, frei]);
  useEffect(() => () => { cleanup(); frei(); }, [cleanup, frei]);

  const oeffne = useCallback(async (): Promise<boolean> => {
    if (stream.current?.getAudioTracks().some((t) => t.readyState === "live")) return true;
    if (typeof MediaRecorder === "undefined" || !navigator.mediaDevices?.getUserMedia) {
      setErr("Dieser Browser kann nicht aufnehmen (MediaRecorder fehlt). Die Seite muss außerdem über HTTPS laufen.");
      return false;
    }
    try {
      // Standard: ohne Rauschunterdrückung, damit Störgeräusche so ankommen, wie sie sind.
      stream.current = await navigator.mediaDevices.getUserMedia({
        audio: { echoCancellation: sauber, noiseSuppression: sauber, autoGainControl: true, channelCount: 1 },
      });
      return true;
    } catch (e) {
      const n = (e as Error).name;
      setErr(n === "NotAllowedError" ? "Mikrofonzugriff verweigert. Erlaube ihn in den Website-Einstellungen des Browsers."
        : n === "NotFoundError" ? "Kein Mikrofon gefunden." : `Mikrofon nicht verfügbar: ${(e as Error).message}`);
      return false;
    }
  }, [sauber]);
  /** Mikrofon vorab öffnen (nur sinnvoll mit halten). */
  const bereit = useCallback(() => { if (halten && !starting.current && !rec.current) oeffne(); }, [halten, oeffne]);

  const start = useCallback((): Promise<boolean> => {
    if (starting.current) return starting.current;
    if (rec.current) return Promise.resolve(true);
    setErr(null);
    const p = (async () => {
      if (!(await oeffne()) || !stream.current) return false;
      const mime = MIMES.find((m) => MediaRecorder.isTypeSupported(m));
      const r = new MediaRecorder(stream.current, mime ? { mimeType: mime, audioBitsPerSecond: 48000 } : undefined);
      chunks.current = [];
      r.ondataavailable = (e) => { if (e.data.size) chunks.current.push(e.data); };
      r.start(250);
      rec.current = r;
      t0.current = performance.now();
      setSek(0);
      setAktiv(true);
      try {
        const ac = new AudioContext();
        ctx.current = ac;
        const an = ac.createAnalyser();
        an.fftSize = 1024;
        ac.createMediaStreamSource(stream.current).connect(an);
        const buf = new Float32Array(an.fftSize);
        let last = 0;
        const tick = (t: number) => {
          raf.current = requestAnimationFrame(tick);
          if (t - last < 60) return;
          last = t;
          an.getFloatTimeDomainData(buf);
          let s = 0;
          for (let i = 0; i < buf.length; i++) s += buf[i] * buf[i];
          const db = 20 * Math.log10(Math.sqrt(s / buf.length) + 1e-7);
          setLevel(Math.max(0, Math.min(1, (db + 55) / 50)));
          setSek((performance.now() - t0.current) / 1000);
        };
        raf.current = requestAnimationFrame(tick);
      } catch { /* Pegel ist nur Anzeige */ }
      return true;
    })();
    starting.current = p;
    p.finally(() => { starting.current = null; });
    return p;
  }, [oeffne]);

  const stop = useCallback(async (): Promise<Aufnahme | null> => {
    if (starting.current) await starting.current;
    const r = rec.current;
    if (!r) return null;
    if (nachlauf) await new Promise((res) => setTimeout(res, nachlauf));
    const duration = (performance.now() - t0.current) / 1000;
    const done = new Promise<void>((res) => { r.onstop = () => res(); });
    try { r.stop(); } catch { /* schon gestoppt */ }
    await done;
    const mime = r.mimeType || "audio/webm";
    const blob = new Blob(chunks.current, { type: mime });
    cleanup();
    if (duration < 0.4 || blob.size < 800) { setErr("Aufnahme war zu kurz."); return null; }
    const ext = mime.includes("mp4") ? "mp4" : mime.includes("ogg") ? "ogg" : "webm";
    return { blob, duration: Math.round(duration * 10) / 10, ext, mime };
  }, [cleanup, nachlauf]);

  const cancel = useCallback(() => { try { rec.current?.stop(); } catch { /* egal */ } cleanup(); }, [cleanup]);

  return { aktiv, level, sek, err, start, stop, cancel, bereit, frei };
}

export function Pegel({ level, aktiv, className = "" }: { level: number; aktiv: boolean; className?: string }) {
  const n = 28;
  const on = Math.round(level * n);
  return (
    <div className={`flex h-5 items-end gap-[2px] ${className}`} role="meter" aria-label="Aufnahmepegel" aria-valuemin={0} aria-valuemax={100} aria-valuenow={Math.round(level * 100)}>
      {Array.from({ length: n }, (_, i) => (
        <i key={i} className={`w-full rounded-[1px] ${aktiv && i < on ? "bg-ink" : "bg-line"}`} style={{ height: `${30 + (i / n) * 70}%` }} />
      ))}
    </div>
  );
}

/** Großer Aufnahmeknopf: tippen startet, erneut tippen beendet. */
export function AufnahmeKnopf({ aktiv, level, sek, onToggle, disabled, hinweis }: {
  aktiv: boolean; level: number; sek: number; onToggle: () => void; disabled?: boolean; hinweis?: string;
}) {
  return (
    <div className="flex items-center gap-4">
      <button
        type="button"
        onClick={onToggle}
        disabled={disabled}
        aria-pressed={aktiv}
        aria-label={aktiv ? "Aufnahme beenden" : "Aufnahme starten"}
        className="relative grid h-[84px] w-[84px] shrink-0 place-items-center rounded-full border-2 border-ink bg-raised transition-transform active:scale-95 disabled:opacity-40"
        style={aktiv ? { boxShadow: `0 0 0 ${2 + level * 12}px color-mix(in srgb, var(--ink) 22%, transparent)` } : undefined}
      >
        <span className={`block bg-ink transition-all ${aktiv ? "h-7 w-7 rounded-[4px]" : "h-12 w-12 rounded-full"}`} />
      </button>
      <div className="min-w-0 flex-1">
        <div className="flex items-baseline gap-2">
          <span className="font-display text-[1.9rem] leading-none font-semibold">{aktiv ? dauer(sek) : "Aufnehmen"}</span>
          {aktiv ? <span className="blinkt text-[0.87rem] text-muted">läuft</span> : null}
        </div>
        <Pegel level={level} aktiv={aktiv} className="mt-1.5 max-w-[260px]" />
        {hinweis ? <p className="mt-1 text-[0.82rem] text-muted">{hinweis}</p> : null}
      </div>
    </div>
  );
}
