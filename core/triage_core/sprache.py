"""Sprach-Layer: Welche Sprache spricht der Sanitäter? Rückfragen dann in dieser Sprache.

Reihenfolge der Quellen (erste sichere gewinnt):
  1. Whisper-Spracherkennung aus dem Audio (wenn Wahrscheinlichkeit ≥ AUDIO_MIN)
  2. Text-Erkennung (lingua, nur auf die bekannten Sprachen beschränkt) ab 3 Wörtern
  3. Schrift (Arabisch/Persisch, Kyrillisch) – greift auch bei Kurzantworten
  4. Sprache der vorigen Äußerung desselben Patienten (Kurzantworten wie „tak“, „nö“ ändern sie nicht)
  5. Deutsch

Die Sprache wählt nur Texte aus (Rückfrage, Vorlesen). Extraktion und Entscheidung hängen nicht davon ab.
"""
from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path

RUECKFRAGEN: dict = json.loads((Path(__file__).with_name("rueckfragen.json")).read_text(encoding="utf-8"))
SPRACHEN = list(RUECKFRAGEN["frage"].keys())  # de, en, pl, it, fr, es, pt, tr, ru, uk, ar, fa
NAMEN: dict = RUECKFRAGEN["namen"]
AUDIO_MIN = 0.6
TEXT_MIN = 0.5
# Sprach-Layer: Die Sprache wird je Patient einmal festgelegt und bleibt. Gewechselt wird nur, wenn eine
# längere Äußerung eindeutig eine andere Sprache ist (Kurzantworten wie „no“, „tak“, „ja“ kippen sie nicht).
WECHSEL_MIN = 0.9
WECHSEL_SEK = 2.5


def audio_sprache(erkannt: str | None, p: float, vorher: str | None, sekunden: float) -> tuple[str | None, bool]:
    """Sprache, in der transkribiert wird, aus Whisper-Erkennung + Sprache des Patienten bisher.
    Rückgabe (Code, gewechselt). Dieselbe Regel steht in modal_app/app.py (Whisper-Container ohne core)."""
    if not vorher:
        return erkannt, False
    if not erkannt or erkannt == vorher:
        return vorher, False
    if p >= WECHSEL_MIN and sekunden >= WECHSEL_SEK and not (_FAMILIE.get(erkannt) and _FAMILIE.get(erkannt) == _FAMILIE.get(vorher)):
        return erkannt, True
    return vorher, False

_ARAB = re.compile(r"[؀-ۿ]")
_FA = re.compile(r"[پچژگکی]")          # nur im Persischen (bzw. persische Formen von k/y)
_KYR = re.compile(r"[Ѐ-ӿ]")
_UK = re.compile(r"[іїєґІЇЄҐ]")
_RU = re.compile(r"[ыэъёЫЭЪЁ]")


def _schrift(text: str) -> str | None:
    if _ARAB.search(text):
        return "fa" if _FA.search(text) else "ar"
    if _KYR.search(text):
        if _UK.search(text):
            return "uk"
        if _RU.search(text):
            return "ru"
        return "kyrillisch"
    return None


@lru_cache(maxsize=1)
def _detector():
    try:
        from lingua import IsoCode639_1, LanguageDetectorBuilder
    except ImportError:
        return None
    # weitere Sprachen: werden erkannt, Rückfrage dann per Modell-Übersetzung
    extra = ["nl", "ro", "cs", "sk", "hr", "sl", "bs", "sr", "sq", "bg", "el", "sv", "da", "nb", "fi", "hu", "lt", "lv", "et",
             "he", "hi", "ur", "vi", "zh", "ja", "ko", "so"]
    codes = [getattr(IsoCode639_1, c.upper()) for c in SPRACHEN + extra if hasattr(IsoCode639_1, c.upper())]
    return LanguageDetectorBuilder.from_iso_codes_639_1(*codes).with_preloaded_language_models().build()


def text_sprache(text: str) -> tuple[str | None, float]:
    """(Code, Sicherheit) aus dem Text allein; (None, 0) wenn zu kurz oder unsicher."""
    t = (text or "").strip()
    if not t:
        return None, 0.0
    d = _detector()
    if d is not None and len(t.split()) >= 3:
        werte = d.compute_language_confidence_values(t)
        if werte:
            top = werte[0]
            code = top.language.iso_code_639_1.name.lower()
            if top.value >= TEXT_MIN:
                return code, float(top.value)
    s = _schrift(t)
    if s and s != "kyrillisch":
        return s, 0.9
    return None, 0.0


_FAMILIE = {"ar": "arab", "fa": "arab", "ru": "kyr", "uk": "kyr"}


def _wechsel_ok(text: str, neu: str, p: float, vorher: str) -> bool:
    """Ein Patient wechselt selten die Sprache: nur bei langer, eindeutiger Äußerung in anderer Schrift/Sprache."""
    if _FAMILIE.get(neu) and _FAMILIE.get(neu) == _FAMILIE.get(vorher):
        return False
    return p >= 0.9 and len(text.split()) >= 5


def erkenne(text: str, vorher: str | None = None, audio: tuple[str | None, float] | None = None,
            standard: str = "de", audio_entschieden: bool = False) -> dict:
    """Sprache dieser Äußerung. audio = (Whisper-Sprache, Wahrscheinlichkeit) oder None.
    audio_entschieden: Der Sprach-Layer vor Whisper hat schon gewählt (in dieser Sprache wurde transkribiert).
    standard: Sprache, wenn sich nichts erkennen lässt. Rückgabe {code, quelle, sicherheit, name}."""
    def out(code, quelle, p):
        return {"code": code, "quelle": quelle, "sicherheit": round(float(p), 3), "name": NAMEN.get(code, code)}

    if audio_entschieden and audio and audio[0] and (audio[1] >= AUDIO_MIN or audio[0] == vorher):
        return out(audio[0], "vorher" if audio[0] == vorher else "audio", audio[1])
    if audio and audio[0] and audio[1] >= AUDIO_MIN:
        # Ohne Vorentscheidung gilt dieselbe Trägheit: ein kurzer, scheinbar sicherer Ausreißer wechselt die Sprache nicht.
        if not vorher or audio[0] == vorher or (audio[1] >= WECHSEL_MIN and len((text or "").split()) >= 5
                                                and not (_FAMILIE.get(audio[0]) and _FAMILIE.get(audio[0]) == _FAMILIE.get(vorher))):
            return out(audio[0], "audio", audio[1])
        return out(vorher, "vorher", 1.0)
    code, p = text_sprache(text)
    if code and vorher and code != vorher and not _wechsel_ok(text, code, p, vorher):
        return out(vorher, "vorher", 1.0)  # Kurzantwort / Fachbegriffe auf Englisch / Nachbarsprache: bleibt
    if code:
        return out(code, "text", p)
    s = _schrift(text or "")
    if s == "kyrillisch" and vorher in ("ru", "uk"):
        return out(vorher, "vorher", 1.0)
    if s == "kyrillisch":
        return out("ru", "schrift", 0.5)
    if vorher:
        return out(vorher, "vorher", 1.0)
    if audio and audio[0]:  # unsicheres Audio ist immer noch besser als raten
        return out(audio[0], "audio", audio[1])
    return out(standard if standard in NAMEN else "de", "standard", 0.0)


def frage_text(felder: list[str], nachhaken: bool, sprache: str, texte: dict | None = None) -> str | None:
    """Rückfrage in `sprache`; None, wenn dort nicht hinterlegt. `texte` = kern-Texte (für überschriebene deutsche Fragen)."""
    if not felder:
        return None
    if sprache == "de" and texte:
        frage, kurz, einl = texte["frage"], texte["kurz"], texte["sammel_einleitung"]
    else:
        frage = RUECKFRAGEN["frage"].get(sprache)
        kurz = RUECKFRAGEN["kurz"].get(sprache)
        einl = RUECKFRAGEN["sammel_einleitung"].get(sprache)
        if not frage or not kurz or not einl:
            return None
    if len(felder) == 1:
        paar = frage.get(felder[0])
        return (paar[1] if nachhaken else paar[0]) if paar else None
    if any(f not in kurz for f in felder):
        return None
    return einl + " " + " ".join(kurz[f] for f in felder)


UEBERSETZ_SYSTEM = ("Du übersetzt kurze Rückfragen eines Sanitäters bei einer Sichtung (Massenanfall von Verletzten) in die "
                    "Zielsprache {name} (ISO-639-1: {code}). Knapp, so wie man es laut sagt. Medizinische Bedeutung exakt "
                    "erhalten, nichts ergänzen, nichts weglassen. Gib NUR die Übersetzung aus.")
