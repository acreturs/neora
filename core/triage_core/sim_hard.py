"""Simulator für hard-* (PROTOKOLL.md §3): antwortet NUR auf die gestellte Frage, aus der strukturierten Wahrheit
(vorgefertigte Antworten je Feld in der Fallsprache). Kein Volltext, kein Label.

Feldzuordnung der Frage: (1) `naechstes_feld` der Pipeline, falls gesetzt; (2) mehrsprachige Schlüsselwörter;
(3) sonst LLM-Klassifikation (Modal, label .../sim). Sammelfragen -> mehrere Antworten aneinander."""
from __future__ import annotations

import json
import re

FELDER = ["gehfaehig", "kritische_blutung", "atmet", "atemfrequenz", "radialispuls", "befolgt"]
KW = {
    "gehfaehig": r"geh|lauf|walk|ambul|yürü|caminar|camina|ходи|ходит|يمش|المشي|steh.*auf",
    "kritische_blutung": r"blut|bleed|kanam|sangr|кровотеч|кров|نزيف|spritz",
    "atemfrequenz": r"pro minute|per minute|/min|atemfrequenz|respiratory rate|breaths|zähl|count|dakikada|solunum say|por minuto|"
                    r"frecuencia respiratoria|за хвилину|частот|في الدقيقة|معدل التنفس|wie schnell atmet|how fast",
    "atmet": r"atmet|atmung|breath|nefes|respira|дих|يتنفس|تنفس",
    "radialispuls": r"puls|pulse|nabız|nabzı|пульс|نبض",
    "befolgt": r"befolg|aufforder|drück|hand drück|command|squeeze|obey|komut|el(imi)? sık|órden|orden|apriet|команд|стисн|أوامر|يضغط|يستجيب",
}
KLASS_SYS = ("Classify which triage findings the question asks about. Findings: gehfaehig (can walk), kritische_blutung "
             "(severe bleeding), atmet (is breathing), atemfrequenz (breaths per minute), radialispuls (radial pulse), "
             "befolgt (follows commands). Answer JSON {\"felder\": [...]} with zero or more of these keys.")
KLASS_SCHEMA = {"type": "object", "properties": {"felder": {"type": "array", "items": {"enum": FELDER}}}, "required": ["felder"]}


def felder_der_frage(frage: str, feld: str | None, klass_fn=None) -> list[str]:
    if feld in FELDER:
        return [feld]
    q = (frage or "").lower()
    hits = [f for f in FELDER if re.search(KW[f], q)]
    if "atemfrequenz" in hits and "atmet" in hits:
        hits.remove("atmet")  # "wie schnell atmet" fragt nach Frequenz
    if hits:
        return hits
    if klass_fn:
        try:
            s = klass_fn(frage)
            d = json.loads(s[s.find("{"): s.rfind("}") + 1])
            return [f for f in d.get("felder", []) if f in FELDER]
        except Exception:  # noqa: BLE001
            return []
    return []


# V14: knappe Antworten wie echte Sanitäter ("ja"/"nein"/Zahl) in Fallsprache; ohne Feldnamen.
KURZ_JN = {"de": ("ja", "nein"), "en": ("yes", "no"), "tr": ("evet", "hayır"), "ar": ("نعم", "لا"), "uk": ("так", "ні"),
           "es": ("sí", "no"), "fr": ("oui", "non"), "pl": ("tak", "nie"), "ru": ("да", "нет"), "fa": ("بله", "نه"),
           "it": ("sì", "no"), "pt": ("sim", "não")}


def kurz_antwort(c: dict, f: str) -> str:
    w = (c.get("expected_fields") or {}).get(f)
    if w is None or c.get("sprache") not in KURZ_JN:
        return c["antworten"][f]  # "nicht geprüft" o. ä. bleibt wörtlich
    if f == "atemfrequenz":
        return str(w)
    ja, nein = KURZ_JN[c["sprache"]]
    return ja if w else nein


def ganzer_text(c: dict) -> str:
    """Für dialog=ganz: erste Äußerung + alle Antworten (alles, was der Sanitäter weiß)."""
    return c["text"] + " " + " ".join(c["antworten"][f] for f in FELDER)


def simuliere_hard(schritt, c: dict, max_runden: int = 6, klass_fn=None, start: str | None = None, kurz: bool = False,
                   audio_start: bytes | None = None, audio_fn=None) -> dict:
    """Mit audio_fn (gesprochene Testsets): schritt(text, state, audio); erste Äußerung = audio_start,
    jede Antwort = audio_fn(felder) (Antwort-Clips aneinander). `text` bleibt die Vorlage zum Vergleich."""
    verlauf, state, text = [], {}, start or c["text"]
    audio = audio_start
    out: dict = {}
    for _ in range(max_runden):
        out = schritt(text, state, audio) if audio_fn else schritt(text, state)
        verlauf.append({"sanitaeter": (out.get("transcript") or text) if audio is not None else text,
                        "vorlage": text if audio is not None else None, "trace": out.get("trace"), "felder": out.get("felder"), "app_frage": out.get("frage"), "kategorie": out.get("kategorie"),
                        "vorlaeufig": out.get("vorlaeufig"), "feld": out.get("naechstes_feld"),
                        "verworfen": [x.get("detail") for x in out.get("checks", []) if x.get("ergebnis") == "verworfen"],
                        "cost_usd": out.get("cost_usd", 0)})
        if out.get("kategorie") or not out.get("frage"):
            break
        fs = [f for f in (out.get("gefragte_felder") or []) if f in FELDER] or \
            felder_der_frage(out["frage"], out.get("naechstes_feld"), klass_fn)
        verlauf[-1]["sim_felder"] = fs
        if not fs:
            text = {"de": "Wie bitte? Was genau soll ich prüfen?", "en": "Sorry, what exactly should I check?"}.get(
                c.get("sprache"), "?")
        else:
            text = (", ".join(kurz_antwort(c, f) for f in fs) if kurz else " ".join(c["antworten"][f] for f in fs))
        audio = audio_fn(fs) if (audio_fn and fs) else None
        state = out.get("state") or {}
    out["dialog"] = verlauf
    out["rueckfragen"] = sum(1 for v in verlauf if v["app_frage"])
    return out
