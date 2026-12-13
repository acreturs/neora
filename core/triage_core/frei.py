"""Harness "frei": kein eingebauter Baum. Das gesamte Wissen (Baum, Fälle, Rückfragen) kommt aus Prompt + Instruktionen.
Der Code prüft nur, ob die Zitate wirklich gesagt wurden. Erfundenes Zitat -> Kategorie gilt nur vorläufig."""
from __future__ import annotations

import json

from .checks import evidence_ok

SCHEMA = {"type": "object", "properties": {
    "wortlaut": {"type": "string"},
    "kategorie": {"enum": ["rot", "gelb", "gruen", "schwarz", "offen"]},
    "vorlaeufig": {"enum": ["rot", "gelb", "gruen", "schwarz"]},
    "fall": {"type": "string"},
    "belege": {"type": "array", "items": {"type": "object", "properties": {
        "aussage": {"type": "string"}, "zitat": {"type": "string"}}, "required": ["aussage", "zitat"]}},
    "rueckfrage": {"type": "string"}},
    "required": ["wortlaut", "kategorie", "vorlaeufig", "belege", "rueckfrage"]}

FORMAT = """Antworte NUR als JSON:
{"wortlaut": was gesagt wurde (wörtlich), "kategorie": "rot|gelb|gruen|schwarz|offen" (offen = noch nicht sicher),
 "vorlaeufig": Kategorie bis zur Klärung, "fall": Name/Nummer des Falls aus den Instruktionen,
 "belege": [{"aussage": Befund, "zitat": wörtliches Zitat aus dem Gesagten}], "rueckfrage": nächste Frage oder ""}"""


def run_frei(text: str, *, chat, prompt: str, state: dict | None, audio_b64: str | None, temperature: float = 0.0,
             format_text: str | None = None, schema_erzwingen: bool = True, opts: dict | None = None) -> dict:
    state = dict(state or {})
    verlauf = list(state.get("_verlauf") or [])
    from .vorlagen import fuellen
    o = opts or {}
    teile = o.get("_teile") or {}
    fmt = format_text if format_text is not None else FORMAT
    if o.get("system_vorlage"):
        system = fuellen(o["system_vorlage"], {**teile, "grundprompt": teile.get("grundprompt", prompt),
                                               "format": fmt, "fall_tabelle": ""})
    else:
        system = (prompt or "").rstrip() + "\n\n" + fmt
    if o.get("user_vorlage"):
        user = fuellen(o["user_vorlage"], {"gesagt": text or "(siehe Audio)", "stand_json": "{}",
                                          "verlauf_json": json.dumps(verlauf, ensure_ascii=False)})
    else:
        user = json.dumps({"bisheriges_gespraech": verlauf, "neu_gesagt": text or "(siehe Audio)"}, ensure_ascii=False)
    roh = chat([{"role": "system", "content": system}, {"role": "user", "content": user}],
               json_schema=SCHEMA if schema_erzwingen else None, temperature=temperature, audio_b64=audio_b64)
    log, d = [], {}
    try:
        s = roh.strip(); d = json.loads(s[s.find("{"): s.rfind("}") + 1])
    except Exception as e:  # noqa: BLE001
        log.append({"feld": "-", "check": "json", "ergebnis": "fehler", "detail": str(e)})
    wortlaut = text or d.get("wortlaut") or ""
    gesamt = " ".join([v.get("gesagt", "") for v in verlauf] + [wortlaut])
    falsch = 0
    for b in d.get("belege") or []:
        ok = evidence_ok(b.get("zitat"), gesamt)
        falsch += not ok
        log.append({"feld": b.get("aussage", "-"), "check": "zitat", "ergebnis": "ok" if ok else "verworfen",
                    "detail": f"„{b.get('zitat')}“" + ("" if ok else " – wurde so nicht gesagt")})
    kat = d.get("kategorie")
    kat = None if kat in (None, "offen") or falsch else kat
    vorl = d.get("vorlaeufig") or "rot"
    frage = (d.get("rueckfrage") or "").strip() or None
    if falsch and not frage:
        frage = "Bitte die Befunde noch einmal kurz bestätigen."
    verlauf.append({"gesagt": wortlaut, "app": frage})
    state["_verlauf"] = verlauf
    return {"harness": "frei", "text": wortlaut, "kategorie": kat, "vorlaeufig": kat or vorl, "fall": d.get("fall"),
            "frage": None if kat else frage, "naechstes_feld": None, "checks": log, "state": state,
            "felder": {}, "moeglich": [], "pfad": [b.get("aussage", "") for b in d.get("belege") or []],
            "system_prompt": system, "user_nachricht": user, "llm_roh": [roh]}
