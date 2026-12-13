"""Prompt-Vorlagen: alles, was ans Modell geht, ist hier als Text mit Platzhaltern definiert und
vom Team komplett überschreibbar (params.system_vorlage, params.user_vorlage, params.sim_prompt).
Nichts wird „unter der Haube“ ergänzt, wenn eine Vorlage gesetzt ist."""
from __future__ import annotations

PLATZHALTER = {
    "system": ["{grundprompt}", "{instruktionen}", "{hintergrund}", "{fall_tabelle}", "{format}"],
    "user": ["{gesagt}", "{stand_json}", "{verlauf_json}"],
    "sim": ["{fall}"],
}

STANDARD = {
    "fallwahl": {
        "system": "{grundprompt}\n\nZusätzliche Anweisungen:\n{instruktionen}\n\n"
                  "Hintergrundinformationen zur Lage (nur als Kontext, keine Befunde daraus ableiten):\n{hintergrund}\n\n"
                  "{fall_tabelle}",
        "user": '{"bisher_bestaetigt": {stand_json}, "gesagt": "{gesagt}"}',
    },
    "frei": {
        "system": "{grundprompt}\n\nZusätzliche Anweisungen:\n{instruktionen}\n\n"
                  "Hintergrundinformationen zur Lage (nur als Kontext, keine Befunde daraus ableiten):\n{hintergrund}\n\n"
                  "{format}",
        "user": '{"bisheriges_gespraech": {verlauf_json}, "neu_gesagt": "{gesagt}"}',
    },
    "sim": "Du bist ein Sanitäter bei einer Sichtung. Das ist die vollständige Beschreibung deines Patienten:\n---\n{fall}\n---\n"
           "Die Triage-App stellt dir eine Frage. Antworte kurz und gesprochen auf Deutsch (ein Satz), NUR mit Informationen\n"
           "aus der Beschreibung. Steht die Antwort nicht in der Beschreibung, antworte genau: Weiß ich nicht.",
}


def fuellen(vorlage: str, werte: dict) -> str:
    """Einfaches Ersetzen (kein str.format, damit JSON-Klammern in Vorlagen erlaubt sind)."""
    out = vorlage
    for k, v in werte.items():
        out = out.replace("{" + k + "}", "" if v is None else str(v))
    return out
