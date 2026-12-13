"""Simulierter Sanitäter für Batch-Läufe: beantwortet Rückfragen aus den erwarteten Feldern (Orakel).
So entstehen im Testlauf echte Gespräche, und Opus kann die Rückfragen bewerten."""
from __future__ import annotations

TEXT = {
    "gehfaehig": ("Ja, kann selbst gehen.", "Nein, kann nicht gehen."),
    "kritische_blutung": ("Ja, starke Blutung.", "Nein, keine starke Blutung."),
    "atmet": ("Ja, atmet.", "Nein, atmet nicht."),
    "radialispuls": ("Ja, Radialispuls tastbar.", "Nein, Radialispuls nicht tastbar."),
    "befolgt": ("Ja, befolgt Aufforderungen.", "Nein, befolgt keine Aufforderungen."),
}


def antwort(feld: str | None, erwartet: dict | None) -> str | None:
    if not feld or not erwartet or feld not in erwartet or erwartet[feld] is None:
        return None
    w = erwartet[feld]
    if feld == "atemfrequenz":
        return f"Atemfrequenz {w} pro Minute."
    ja, nein = TEXT.get(feld, (f"{feld}: ja", f"{feld}: nein"))
    return ja if w else nein


def erster_satz(text: str) -> str:
    import re
    teile = re.split(r"(?<=[.!?])\s+", text.strip())
    return teile[0] if teile and len(teile[0]) > 15 else " ".join(teile[:2])


def simuliere(schritt, erster_text: str, erwartet: dict | None, max_runden: int = 6, antwort_fn=None) -> dict:
    """schritt(text, state) -> Ergebnis-Dict. Liefert letztes Ergebnis plus Gesprächsverlauf."""
    verlauf, state, text = [], {}, erster_text
    out: dict = {}
    for i in range(max_runden):
        out = schritt(text, state)
        verlauf.append({"sanitaeter": text, "trace": out.get("trace"), "felder": out.get("felder"), "app_frage": out.get("frage"), "kategorie": out.get("kategorie"),
                        "vorlaeufig": out.get("vorlaeufig"), "verworfen": [c["detail"] for c in out.get("checks", [])
                                                                          if c.get("ergebnis") == "verworfen"],
                        "cost_usd": out.get("cost_usd", 0)})
        if out.get("kategorie") or not out.get("frage"):
            break
        gefragt = out.get("gefragte_felder") or ([out["naechstes_feld"]] if out.get("naechstes_feld") else [])
        teile = [antwort(f, erwartet) for f in gefragt]
        a = " ".join(teile) if teile and all(teile) else None  # Sammelfrage: alle Antworten aus den erwarteten Feldern
        if a is None and antwort_fn:
            a = antwort_fn(out.get("frage"))
        if a is None:
            verlauf[-1]["hinweis"] = "Simulator kennt die Antwort nicht – Gespräch endet offen."
            break
        state, text = out.get("state") or {}, a
    out["dialog"] = verlauf
    out["rueckfragen"] = sum(1 for v in verlauf if v["app_frage"])
    out["cost_usd"] = round(sum(v["cost_usd"] or 0 for v in verlauf), 5)
    return out
