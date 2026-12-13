"""Harness "fallwahl": Das Modell wählt aus ALLEN flachen Fällen einen und belegt jeden Punkt mit Zitat.
Der Code prüft jedes Zitat, hakt nur belegte Punkte ab, streicht widersprochene Fälle und fragt
gezielt nach dem ersten offenen Punkt. Das Modell entscheidet nie selbst über die Kategorie.
"""
from __future__ import annotations

import json
from pathlib import Path

from .checks import beleg_zahl_ok, evidence_ok

KNOWLEDGE = Path(__file__).resolve().parents[2] / "knowledge"
GEFAHR = ["rot", "schwarz", "gelb", "gruen"]  # vorläufig gilt die gefährlichste noch mögliche


def load_faelle(path: Path | None = None) -> dict:
    return json.loads((path or KNOWLEDGE / "faelle.json").read_text())


def faelle_aus_text(text: str | None) -> dict | None:
    """Sucht in den Instruktionen einen JSON-Block mit "punkte" und "faelle" (gleiches Format wie knowledge/faelle.json).
    Damit entscheidet der Code nach EUREM Baum statt nach dem eingebauten mSTaRT."""
    if not text or "{" not in text:
        return None
    start = text.find("{")
    tiefe = 0
    for i in range(start, len(text)):
        tiefe += {"{": 1, "}": -1}.get(text[i], 0)
        if tiefe == 0:
            try:
                d = json.loads(text[start:i + 1])
            except ValueError:
                return None
            if isinstance(d, dict) and isinstance(d.get("faelle"), list) and isinstance(d.get("punkte"), dict):
                d.setdefault("reihenfolge", list(d["punkte"]))
                for p in d["punkte"].values():
                    p.setdefault("typ", "bool"); p.setdefault("text", ""); p.setdefault("frage", p["text"] + "?")
                    p.setdefault("nachhaken", p["frage"])
                return d
            return None
    return None


def faelle_tabelle(f: dict) -> str:
    zeilen = []
    for c in f["faelle"]:
        bed = []
        for p, soll in c["wenn"].items():
            t = f["punkte"][p]["text"]
            bed.append(f"{t} {soll}" if isinstance(soll, str) else (t if soll else f"NICHT {t}"))
        zeilen.append(f"- {c['id']}: " + " · ".join(bed))
    return "Fälle:\n" + "\n".join(zeilen) + "\n\nPunkte (Namen für 'belege'): " + ", ".join(f["reihenfolge"])


def schema(f: dict) -> dict:
    props = {}
    for p, spec in f["punkte"].items():
        wert = {"bool": {"type": "boolean"}, "int": {"type": "integer"}}[spec["typ"]]
        props[p] = {"anyOf": [{"type": "null"}, {"type": "object", "properties": {"wert": wert, "zitat": {"type": "string"}},
                                                 "required": ["wert", "zitat"]}]}
    return {"type": "object", "properties": {
        "wortlaut": {"type": "string"},
        "fall": {"enum": [c["id"] for c in f["faelle"]]},
        "belege": {"type": "object", "properties": props, "required": list(props)}},
        "required": ["wortlaut", "fall", "belege"]}


def _erfuellt(soll, ist) -> bool:
    if isinstance(soll, str):
        op, zahl = (soll[:2], soll[2:]) if soll[:2] in (">=", "<=") else (soll[:1], soll[1:])
        z = float(zahl)
        return {">": ist > z, "<": ist < z, ">=": ist >= z, "<=": ist <= z}[op]
    return ist == soll


def pruefe_belege(belege: dict, text: str, f: dict) -> tuple[dict, list]:
    """Nur Punkte mit echtem Zitat und stimmiger Zahl kommen durch."""
    ok, log = {}, []
    for p, b in (belege or {}).items():
        if p not in f["punkte"] or not isinstance(b, dict):
            continue
        spec, wert, zitat = f["punkte"][p], b.get("wert"), (b.get("zitat") or "").strip()
        if wert is None or not zitat or zitat.lower().strip(" .\"„“") in ("fehlt", "null", "none", "-", "nicht gesagt", "n/a"):
            continue
        typ_ok = isinstance(wert, bool) if spec["typ"] == "bool" else (isinstance(wert, (int, float)) and not isinstance(wert, bool))
        grund = None
        if not typ_ok:
            grund = "falscher Typ"
        elif not evidence_ok(zitat, text):
            grund = "Zitat wurde so nicht gesagt"
        elif spec["typ"] != "bool" and not beleg_zahl_ok(wert, zitat):
            grund = "Zahl im Zitat passt nicht zum Wert"
        elif spec["typ"] != "bool" and not (spec.get("min", -1e9) <= wert <= spec.get("max", 1e9)):
            grund = "außerhalb des plausiblen Bereichs"
        log.append({"feld": p, "check": "zitat", "ergebnis": "verworfen" if grund else "ok",
                    "detail": f"„{zitat}“ → {wert}" + (f" – {grund}" if grund else "")})
        if not grund:
            ok[p] = {"wert": wert, "zitat": zitat}
    return ok, log


def bewerte(state: dict, f: dict, gewaehlt: str | None = None) -> dict:
    """Reine Logik ohne Modell: Fälle abgleichen, Kategorie oder nächste Rückfrage bestimmen."""
    known = {k: v for k, v in state.items() if not k.startswith("_")}
    faelle = []
    for c in f["faelle"]:
        bed = []
        for p in f["reihenfolge"]:
            if p not in c["wenn"]:
                continue
            soll = c["wenn"][p]
            ist = known.get(p)
            st = "offen" if ist is None else ("ok" if _erfuellt(soll, ist) else "widerspricht")
            bed.append({"punkt": p, "soll": soll, "ist": ist, "status": st})
        s = "ausgeschlossen" if any(b["status"] == "widerspricht" for b in bed) else (
            "erfuellt" if all(b["status"] == "ok" for b in bed) else "moeglich")
        faelle.append({"id": c["id"], "kategorie": c["kategorie"], "status": s, "bedingungen": bed,
                       "massnahme": c.get("massnahme")})
    rest = [c for c in faelle if c["status"] != "ausgeschlossen"]
    fertig = [c for c in rest if c["status"] == "erfuellt"]
    kats = {c["kategorie"] for c in rest}
    out = {"faelle": faelle, "kategorie": None, "vorlaeufig": "rot", "naechstes_feld": None, "frage": None,
           "moeglich": sorted(kats, key=GEFAHR.index), "fall": None, "massnahmen": []}
    if fertig:
        best = min(fertig, key=lambda c: GEFAHR.index(c["kategorie"]))
        out.update(kategorie=best["kategorie"], vorlaeufig=best["kategorie"], fall=best["id"])
    elif len(kats) == 1:
        k = kats.pop()
        out.update(kategorie=k, vorlaeufig=k, fall="/".join(c["id"] for c in rest))
    elif rest:
        out["vorlaeufig"] = min(kats, key=GEFAHR.index)
        ziel = next((c for c in rest if c["id"] == gewaehlt), None) or min(rest, key=lambda c: GEFAHR.index(c["kategorie"]))
        p = next(b["punkt"] for b in ziel["bedingungen"] if b["status"] == "offen")
        nachhaken = state.get("_gefragt") == p
        out.update(naechstes_feld=p, frage=f["punkte"][p]["nachhaken" if nachhaken else "frage"], ziel_fall=ziel["id"])
    else:
        out["frage"] = "Die Angaben widersprechen sich – bitte die Befunde noch einmal kurz nennen."
    out["massnahmen"] = [c["massnahme"] for c in rest if c.get("massnahme") and c["status"] == "erfuellt"]
    return out


def run_fallwahl(text: str, *, chat, prompt: str, state: dict | None, audio_b64: str | None,
                 temperature: float = 0.0, f: dict | None = None, opts: dict | None = None) -> dict:
    o = opts or {}
    teile = o.get("_teile") or {}
    eigen = f is None and (faelle_aus_text(teile.get("instruktionen")) or faelle_aus_text(prompt))
    f = f or eigen or load_faelle()
    state = dict(state or {})
    from .vorlagen import fuellen
    stand = {k: v for k, v in state.items() if not k.startswith("_")}
    if o.get("system_vorlage"):
        system = fuellen(o["system_vorlage"], {**teile, "grundprompt": teile.get("grundprompt", prompt),
                                               "fall_tabelle": faelle_tabelle(f), "format": o.get("format") or ""})
    else:
        system = (prompt or "").rstrip() + "\n\n" + faelle_tabelle(f)
        if o.get("format"):
            system += "\n\n" + o["format"]
    if o.get("user_vorlage"):
        user = fuellen(o["user_vorlage"], {"gesagt": text or "(siehe Audio)", "verlauf_json": "[]",
                                          "stand_json": json.dumps(stand, ensure_ascii=False)})
    else:
        user = json.dumps({"bisher_bestaetigt": stand, "gesagt": text or "(siehe Audio)"}, ensure_ascii=False)
    roh = chat([{"role": "system", "content": system}, {"role": "user", "content": user}],
               json_schema=schema(f) if o.get("schema_erzwingen", True) is not False else None,
               temperature=temperature, audio_b64=audio_b64)
    log, gewaehlt, wortlaut = [], None, text
    try:
        s = roh.strip()
        d = json.loads(s[s.find("{"): s.rfind("}") + 1])
        gewaehlt = d.get("fall")
        wortlaut = text or d.get("wortlaut") or ""
        if not text:
            log.append({"feld": "-", "check": "zitat", "ergebnis": "hinweis",
                        "detail": "Kein unabhängiges Transkript – Zitate gegen den Wortlaut des Modells geprüft."})
        ok, l2 = pruefe_belege(d.get("belege"), wortlaut, f)
        log += l2
    except Exception as e:  # noqa: BLE001
        ok = {}
        log.append({"feld": "-", "check": "json", "ergebnis": "fehler", "detail": str(e)})
    belege = dict(state.get("_belege") or {})
    for p, b in ok.items():
        state[p] = b["wert"]
        belege[p] = b["zitat"]
    state["_belege"] = belege
    erg = bewerte(state, f, gewaehlt)
    state["_gefragt"] = erg["naechstes_feld"]
    felder = {k: v for k, v in state.items() if not k.startswith("_")}
    return {"harness": "fallwahl", "text": wortlaut, "modell_fall": gewaehlt, "felder": felder, "state": state,
            "checkliste": {p: ({"wert": felder[p], "zitat": belege.get(p)} if p in felder else None) for p in f["reihenfolge"]},
            "checks": log, "llm_roh": [roh], "system_prompt": system, "user_nachricht": user, "baum": "eigener Baum aus den Instruktionen" if eigen else "eingebauter mSTaRT-Baum",
            "pfad": [f"Modell wählte {gewaehlt}"] + [f"{c['id']} ({c['kategorie']}): {c['status']}" for c in erg["faelle"]],
            **erg}
