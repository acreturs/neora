"""Regelbasierte Extraktion ohne Sprachmodell.

Dient zweifach: als Baseline (Harness "regex") und als unabhängiger
Gegencheck für die LLM-Extraktion.
"""
from __future__ import annotations

import re

from .numbers import normalize_numbers

NEG = r"(?:nicht|kein|keine|keinen|nie|ohne)"


def _norm(text: str) -> str:
    t = normalize_numbers(text.lower())
    return re.sub(r"\s+", " ", t)


def _last_clause(text: str, pattern: str) -> re.Match | None:
    """Letzter Treffer gilt (Korrekturen wie 'nee doch nicht')."""
    ms = list(re.finditer(pattern, text))
    return ms[-1] if ms else None


def _bool_field(t: str, pos: list[str], neg: list[str]) -> tuple[bool | None, str | None]:
    best: tuple[int, bool, str] | None = None
    for val, pats in ((True, pos), (False, neg)):
        for p in pats:
            m = _last_clause(t, p)
            if m and (best is None or m.end() >= best[0]):
                best = (m.end(), val, m.group(0))
    if best is None:
        return None, None
    return best[1], best[2]


def extract(text: str) -> dict:
    t = _norm(text)
    out: dict[str, dict | None] = {}

    def put(name, val, beleg):
        out[name] = None if val is None else {"wert": val, "beleg": beleg, "sicher": True}

    # Gehfähigkeit
    put("gehfaehig", *_bool_field(
        t,
        [r"(?<!nicht )(?<!kein )\b(läuft|geht selbst|kann gehen|kann laufen|steht auf|gehfähig|ist gehfähig)\b"],
        [rf"\b(kann {NEG} (gehen|laufen|aufstehen)|{NEG} gehfähig|nicht gehfähig|kann nicht aufstehen|liegt am boden|bleibt liegen)\b",
         rf"\b{NEG} (läuft|geht)\b"]))

    # Kritische Blutung
    put("kritische_blutung", *_bool_field(
        t,
        [r"\b(spritz\w*|pulsierend\w*|massive?n? blutung|blutet (sehr )?stark|starke blutung|stark blutend)\b"],
        [rf"\b(blutet {NEG} stark|{NEG}e? (starke |kritische )?blutung|blutet {NEG}|blutet (nur )?leicht|keine blutung)\b"]))

    # Atmung
    put("atmet", *_bool_field(
        t,
        [r"\b(atmet|atmung (ist )?(da|vorhanden)|atmung vorhanden|schnappatmung)\b(?! nicht)"],
        [r"\b(atmet nicht|keine atmung|atmung (ist )?(nicht da|weg|fehlt)|kein atem)\b"]))

    # Atemfrequenz
    af = None
    m = _last_clause(t, r"(\d{1,2}) (?:atemzüge |atemzuege |mal )?in (\d{1,2}) sekunden")
    if m and int(m.group(2)) > 0:
        af = (round(int(m.group(1)) * 60 / int(m.group(2))), m.group(0))
    m2 = _last_clause(t, r"(?:atemfrequenz|af|atmung)\D{0,25}?(\d{1,3})|(\d{1,3}) ?(?:pro minute|/min|atemzüge pro minute|die minute)")
    if m2 and (af is None or m2.start() > (m.start() if m else -1)):
        n = int(m2.group(1) or m2.group(2))
        if 0 <= n <= 80:
            af = (n, m2.group(0))
    put("atemfrequenz", *(af if af else (None, None)))

    # Radialispuls
    put("radialispuls", *_bool_field(
        t,
        [r"\b(radialis(puls)? (ist )?(gut )?(tastbar|da|vorhanden)|puls (ist )?(am handgelenk )?(tastbar|da|vorhanden))\b"],
        [rf"\b(radialis(puls)? (ist )?({NEG}|kaum) (tastbar|da)|kein (radialis)?puls|puls (ist )?({NEG}|kaum) (tastbar|da)|{NEG} tastbar|doch nicht)\b"]))

    # Rekap
    m = _last_clause(t, r"(?:rekap\w*|nagelbett\w*)\D{0,20}?(\d+(?:[.,]\d+)?) ?(?:sek|s\b)")
    put("rekap_sek", *( (float(m.group(1).replace(",", ".")), m.group(0)) if m else (None, None)))

    # Befolgt Aufforderungen
    put("befolgt", *_bool_field(
        t,
        [r"\b(befolgt (die )?aufforderungen|drückt (meine )?hand|reagiert auf ansprache|ansprechbar|antwortet|orientiert)\b"],
        [rf"\b(befolgt {NEG}|{NEG} ansprechbar|nicht ansprechbar|bewusstlos|reagiert {NEG}|reagiert nicht|keine reaktion)\b"]))
    return out
