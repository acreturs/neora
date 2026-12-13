"""Deutsche Zahlwörter (0–199) in Zahlen umwandeln, z. B. "fünfunddreißig" -> 35."""
from __future__ import annotations

import re

_UNITS = {"null": 0, "ein": 1, "eins": 1, "eine": 1, "einen": 1, "zwei": 2, "zwo": 2, "drei": 3, "vier": 4,
          "fünf": 5, "fuenf": 5, "sechs": 6, "sieben": 7, "acht": 8, "neun": 9}
_TEENS = {"zehn": 10, "elf": 11, "zwölf": 12, "zwoelf": 12, "dreizehn": 13, "vierzehn": 14, "fünfzehn": 15,
          "fuenfzehn": 15, "sechzehn": 16, "siebzehn": 17, "achtzehn": 18, "neunzehn": 19}
_TENS = {"zwanzig": 20, "dreißig": 30, "dreissig": 30, "vierzig": 40, "fünfzig": 50, "fuenfzig": 50,
         "sechzig": 60, "siebzig": 70, "achtzig": 80, "neunzig": 90}


def word_to_int(w: str) -> int | None:
    w = w.lower().strip()
    if w.isdigit():
        return int(w)
    base = 0
    if w.startswith("hundert"):
        base, w = 100, w[len("hundert"):]
        if not w:
            return 100
    elif w.startswith("einhundert"):
        base, w = 100, w[len("einhundert"):]
        if not w:
            return 100
    if w in _UNITS:
        return base + _UNITS[w]
    if w in _TEENS:
        return base + _TEENS[w]
    if w in _TENS:
        return base + _TENS[w]
    m = re.fullmatch(r"(\w+?)und(\w+)", w)
    if m and m.group(1) in _UNITS and m.group(2) in _TENS:
        return base + _UNITS[m.group(1)] + _TENS[m.group(2)]
    return None


_TOKEN = re.compile(r"[a-zäöüß]+|\d+", re.I)


def normalize_numbers(text: str) -> str:
    """Ersetzt Zahlwörter durch Ziffern (nur ab 2, damit 'ein Patient' unverändert bleibt)."""
    def repl(m: re.Match) -> str:
        n = word_to_int(m.group(0))
        return str(n) if n is not None and n >= 2 else m.group(0)
    return _TOKEN.sub(repl, text)
