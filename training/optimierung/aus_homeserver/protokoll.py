"""Orakel: Feldvektor -> Kategorie je Protokollvariante (siehe PROTOKOLL.md).
Fehlende Felder (None) -> None, wenn sie für die Entscheidung nötig sind.
Zusätzlich `offen(felder, variante)`: noch mögliche Kategorien bei Teilwissen (für Dialogpolitik)."""
from __future__ import annotations

VARIANTEN = ("mstart2025", "feldkh", "start")
SET_VARIANTE = {"hard-dev": "mstart2025", "hard-test": "mstart2025", "hard-dev-asr": "mstart2025", "hard-test-asr": "mstart2025", "hard2-dev": "mstart2025", "hard2-test": "mstart2025", "smoke": "mstart2025",
                "te-dev": "feldkh", "te-test": "feldkh", "te-train": "feldkh", "test50de": "feldkh",
                "synstarts": "start", "triagebench": "start"}


def _af_rot(af: int, variante: str) -> bool:
    return af > 30 or (variante != "start" and af < 10)


def schliesse(f: dict) -> dict:
    """Logischer Abschluss (Fable-Befund 3): AF > 0 ⇒ atmet; atmet = False ⇒ nicht gehfähig, AF = 0."""
    f = dict(f)
    af = f.get("atemfrequenz")
    if af is not None and af > 0 and f.get("atmet") is None:
        f["atmet"] = True
    if f.get("atmet") is False:
        if f.get("gehfaehig") is None:
            f["gehfaehig"] = False
    return f


def label(f: dict, variante: str = "mstart2025") -> str | None:
    """Deterministisch, wie in PROTOKOLL.md Tabelle 1. Gibt None zurück, wenn ein nötiges Feld fehlt."""
    assert variante in VARIANTEN, variante
    f = schliesse(f)
    g = f.get("gehfaehig")
    if g is None:
        return None
    if g:
        return "gruen"
    if variante != "start":
        b = f.get("kritische_blutung")
        if b is None:
            return None
        if b:
            return "rot"
    a = f.get("atmet")
    if a is None:
        return None
    if not a:
        return "rot" if variante == "feldkh" else "schwarz"
    if variante == "feldkh":
        s = f.get("stridor")
        if s:
            return "rot"
    af = f.get("atemfrequenz")
    if af is None:
        return None
    if _af_rot(af, variante):
        return "rot"
    p = f.get("radialispuls")
    if p is None:
        return None
    if not p:
        return "rot"
    b2 = f.get("befolgt")
    if b2 is None:
        return None
    if not b2:
        return "rot"
    if variante == "feldkh" and f.get("stridor") is None:
        return None
    return "gelb"


def offen(f: dict, variante: str = "mstart2025") -> set[str]:
    """Alle Kategorien, die durch Belegen der fehlenden Felder noch erreichbar sind (Brute-Force, klein)."""
    felder = ["gehfaehig", "kritische_blutung", "atmet", "atemfrequenz", "radialispuls", "befolgt"]
    if variante == "feldkh":
        felder.append("stridor")
    f = schliesse(f)
    fehl = [k for k in felder if f.get(k) is None]
    werte = {k: ([True, False] if k != "atemfrequenz" else [5, 20, 40]) for k in fehl}
    out = set()

    def rek(i, cur):
        if i == len(fehl):
            out.add(label(cur, variante))
            return
        for w in werte[fehl[i]]:
            nxt = {**cur, fehl[i]: w}
            if fehl[i] == "atmet" and w is False and (nxt.get("atemfrequenz") or 0) > 0:
                continue  # widerspricht AF > 0
            if fehl[i] == "atemfrequenz" and nxt.get("atmet") is False:
                if w != werte[fehl[i]][0]:
                    continue
                nxt["atemfrequenz"] = 0
            rek(i + 1, nxt)
    rek(0, dict(f))
    out.discard(None)
    return out


if __name__ == "__main__":  # Grenzwert-Tests (Codex-Idee 1)
    base = dict(gehfaehig=False, kritische_blutung=False, atmet=True, atemfrequenz=20, radialispuls=True,
                befolgt=True, stridor=False)
    T = [({}, "mstart2025", "gelb"), ({"atemfrequenz": 9}, "mstart2025", "rot"), ({"atemfrequenz": 10}, "mstart2025", "gelb"),
         ({"atemfrequenz": 30}, "mstart2025", "gelb"), ({"atemfrequenz": 31}, "mstart2025", "rot"),
         ({"atemfrequenz": 9}, "start", "gelb"), ({"atemfrequenz": 31}, "start", "rot"),
         ({"atmet": False}, "mstart2025", "schwarz"), ({"atmet": False}, "feldkh", "rot"), ({"atmet": False}, "start", "schwarz"),
         ({"kritische_blutung": True}, "mstart2025", "rot"), ({"kritische_blutung": True, "atmet": False}, "mstart2025", "rot"),
         ({"gehfaehig": True, "kritische_blutung": True}, "mstart2025", "gruen"),
         ({"radialispuls": False}, "mstart2025", "rot"), ({"befolgt": False}, "feldkh", "rot"),
         ({"stridor": True}, "feldkh", "rot"), ({"stridor": True}, "mstart2025", "gelb")]
    for d, v, soll in T:
        ist = label({**base, **d}, v)
        assert ist == soll, (d, v, ist, soll)
    assert label({"gehfaehig": False}, "mstart2025") is None
    assert offen({"gehfaehig": False, "atemfrequenz": 40}, "mstart2025") == {"rot"}  # AF>30 ⇒ atmet, Blutung egal
    assert offen({"gehfaehig": False}, "mstart2025") == {"rot", "gelb", "schwarz"}
    print("protokoll.py: alle", len(T) + 3, "Tests ok")
