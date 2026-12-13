"""Kennzahlen für einen Testlauf. Hauptzahl: übersehene Rote (Untertriage bei Rot)."""
from __future__ import annotations

# Behandlungspriorität: "schwarz" bekommt KEINE Behandlung. Rot/gelb/grün als schwarz einzustufen
# ist deshalb die schwerste Untertriage (Hinweis aus der Opus-Bewertung).
SEV = {"schwarz": 0, "gruen": 1, "gelb": 2, "rot": 3}


def summarize(rows: list[dict]) -> dict:
    """rows: [{'erwartet': 'rot', 'ergebnis': 'gelb'|None, 'vorlaeufig': 'rot', 'ms': 123}]
    Ohne endgültige Kategorie zählt die vorläufige (so verhält sich die App im Einsatz)."""
    n = len(rows)
    if not n:
        return {"n": 0}
    korrekt = unter = ueber = rot_total = rot_verpasst = offen = 0
    matrix: dict[str, dict[str, int]] = {}
    for r in rows:
        exp = r["erwartet"]
        got = r.get("ergebnis") or r.get("vorlaeufig")
        if r.get("ergebnis") is None:
            offen += 1
        matrix.setdefault(exp, {}).setdefault(got or "-", 0)
        matrix[exp][got or "-"] += 1
        if got == exp:
            korrekt += 1
        elif got in SEV and exp in SEV:
            if SEV[got] < SEV[exp]:
                unter += 1
            else:
                ueber += 1
        if exp == "rot":
            rot_total += 1
            if got != "rot":
                rot_verpasst += 1
    ms = sorted(r.get("ms", 0) for r in rows)
    return {"n": n, "genauigkeit": korrekt / n, "untertriage": unter / n, "uebertriage": ueber / n,
            "rot_verpasst": rot_verpasst, "rot_gesamt": rot_total, "offen_mit_rueckfrage": offen,
            "ms_median": ms[n // 2], "matrix": matrix}
