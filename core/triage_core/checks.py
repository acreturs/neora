"""Gegenchecks (Leitplanken) zwischen LLM-Extraktion und Regel-Engine.

Jeder Check kann ein Feld verwerfen (-> unbekannt -> Rückfrage) und erzeugt
einen Eintrag, damit in der UI sichtbar ist, warum.
"""
from __future__ import annotations

import re
from difflib import SequenceMatcher

from .numbers import normalize_numbers


def _n(s: str) -> str:
    s = normalize_numbers(s.lower())
    s = re.sub(r"[^\wäöüß ]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def evidence_ok(beleg: str | None, text: str, min_ratio: float = 0.85) -> bool:
    """Beleg muss (fast) wörtlich im Text stehen."""
    if not beleg:
        return False
    b, t = _n(beleg), _n(text)
    if not b:
        return False
    if b in t:
        return True
    # Toleranz für kleine Abweichungen: bestes Fenster gleicher Länge
    w = len(b)
    best = max((SequenceMatcher(None, b, t[i:i + w]).ratio() for i in range(0, max(1, len(t) - w + 1), 3)), default=0)
    return best >= min_ratio


def beleg_zahl_ok(val, beleg: str | None) -> bool:
    """Enthält der Beleg Zahlen, muss der Wert eine davon sein oder sich aus 'x in y Sekunden' ergeben."""
    nums = [float(x.replace(",", ".")) for x in re.findall(r"\d+(?:[.,]\d+)?", normalize_numbers((beleg or "").lower()))]
    if not nums:
        return True
    if any(abs(n - val) < 1e-6 for n in nums):
        return True
    if len(nums) >= 2 and nums[1] > 0 and abs(round(nums[0] * 60 / nums[1]) - val) <= 1:
        return True
    return False


def range_ok(name: str, val, spec: dict) -> bool:
    typ = spec.get("typ")
    if typ == "bool":
        return isinstance(val, bool)
    if typ in ("int", "float"):
        if isinstance(val, bool) or not isinstance(val, (int, float)):
            return False
        return spec.get("min", -1e9) <= val <= spec.get("max", 1e9)
    return True


def apply_checks(llm_fields: dict, text: str, tree: dict, *, rule_fields: dict | None = None,
                 samples: list[dict] | None = None, enabled: set[str] | None = None) -> tuple[dict, list[dict]]:
    """Gibt (geprüfte Feldwerte {name: wert}, Check-Protokoll) zurück."""
    enabled = enabled or {"beleg", "bereich", "regel_abgleich", "konsistenz", "asymmetrie"}
    specs = tree["felder"]
    out: dict = {}
    log: list[dict] = []

    def drop(name, check, detail):
        log.append({"feld": name, "check": check, "ergebnis": "verworfen", "detail": detail})

    for name, spec in specs.items():
        item = llm_fields.get(name)
        if item is None:
            continue
        val, beleg, sicher = item.get("wert"), item.get("beleg"), item.get("sicher", True)
        if val is None:
            continue
        if "bereich" in enabled and not range_ok(name, val, spec):
            drop(name, "bereich", f"Wert {val!r} unplausibel"); continue
        if "beleg" in enabled and not evidence_ok(beleg, text):
            drop(name, "beleg", f"Beleg {beleg!r} steht nicht im Text"); continue
        if "beleg" in enabled and spec.get("typ") in ("int", "float") and not beleg_zahl_ok(val, beleg):
            drop(name, "beleg_zahl", f"Wert {val!r} passt nicht zur Zahl im Beleg {beleg!r}"); continue
        if "konsistenz" in enabled and samples:
            vals = [(s.get(name) or {}).get("wert") for s in samples]
            if any(v != val for v in vals):
                drop(name, "konsistenz", f"Stichproben uneinig: {[val] + vals}"); continue
        if "regel_abgleich" in enabled and rule_fields:
            r = rule_fields.get(name)
            if r is not None and r.get("wert") != val:
                rv = r.get("wert")
                drop(name, "regel_abgleich", f"Regel liest {rv!r}, Modell {val!r}"); continue
        if "asymmetrie" in enabled and "senkt_dringlichkeit_wenn" in spec and val == spec["senkt_dringlichkeit_wenn"] and not sicher:
            drop(name, "asymmetrie", "entwarnender Wert ohne Sicherheit -> nachfragen"); continue
        out[name] = val
        log.append({"feld": name, "check": "alle", "ergebnis": "ok", "detail": beleg})
    return out, log


def warnwort_check(text: str, kategorie: str | None, vorlaeufig: str, tree: dict) -> dict | None:
    t = _n(text)
    for wort in tree.get("warnwoerter", {}).get("rot", []):
        if _n(wort) in t and (kategorie or vorlaeufig) in ("gruen", "gelb"):
            return {"feld": "-", "check": "warnwort", "ergebnis": "eskaliert",
                    "detail": f"'{wort}' erwähnt, Ergebnis wäre {kategorie or vorlaeufig} -> rot bis geklärt"}
    return None
