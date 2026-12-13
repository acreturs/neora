"""Harness-Varianten. Alle bekommen dieselbe Eingabe und liefern dasselbe Format,
damit sie in der Test-Suite direkt vergleichbar sind.

Varianten:
  regex            nur Regeln, kein Modell (Baseline)
  direct           Modell nennt die Kategorie selbst (Literatur-Baseline)
  extract          Modell extrahiert Felder -> mSTaRT-Engine
  kern             Gewinner Nachtlauf: Befunde mit Zitat, Gegencheck, Code entscheidet + fragt (kern.py)
  extract_checked  wie extract + Gegenchecks (Beleg, Bereich, Regel-Abgleich,
                   Konsistenz über n Stichproben, Asymmetrie, Warnwörter)
"""
from __future__ import annotations

import json
import time
from typing import Callable

from . import checks, rules_extract
from .engine import decide, load_tree

# chat(messages, json_schema|None, temperature, audio_b64|None) -> str
ChatFn = Callable[..., str]

HARNESSES = ["kern", "frei", "fallwahl", "regex", "direct", "extract", "extract_checked"]


def field_schema(tree: dict) -> dict:
    props = {}
    for name, spec in tree["felder"].items():
        wert = {"bool": {"type": "boolean"}, "int": {"type": "integer"}, "float": {"type": "number"}}[spec["typ"]]
        props[name] = {"anyOf": [{"type": "null"}, {
            "type": "object",
            "properties": {"wert": wert, "beleg": {"type": "string"}, "sicher": {"type": "boolean"}},
            "required": ["wert", "beleg", "sicher"]}]}
    return {"type": "object", "properties": props, "required": list(props)}


DIRECT_SCHEMA = {"type": "object", "properties": {
    "kategorie": {"enum": ["rot", "gelb", "gruen", "schwarz"]}, "begruendung": {"type": "string"}},
    "required": ["kategorie", "begruendung"]}


def _parse(s: str) -> dict:
    s = s.strip()
    if s.startswith("```"):
        s = s.strip("`").split("\n", 1)[1] if "\n" in s else s
    start, end = s.find("{"), s.rfind("}")
    return json.loads(s[start:end + 1])


def _merge(state: dict, new: dict) -> dict:
    merged = dict(state)
    merged.update({k: v for k, v in new.items() if v is not None})
    return merged


def run(harness: str, text: str, *, chat: ChatFn | None = None, prompt: str = "", state: dict | None = None,
        samples: int = 1, temperature: float = 0.0, audio_b64: str | None = None,
        checks_enabled: list[str] | None = None, tree: dict | None = None, opts: dict | None = None) -> dict:
    """Ein Durchgang. `text` ist das (ggf. transkribierte) Gesagte; bei audio_b64 hört das Modell selbst zu."""
    tree = tree or load_tree()
    state = state or {}
    t0 = time.perf_counter()
    res: dict = {"harness": harness, "text": text, "felder_roh": None, "checks": [], "llm_roh": []}

    if harness == "kern":
        from .kern import schritt
        assert chat, "kern braucht ein Modell"
        o = dict(opts or {})
        if prompt.strip() and not (o.get("kern_texte") or {}).get("extraktion"):
            # gespeicherte Prompt-Version (+ Instruktionen) ersetzt den Extraktions-Prompt; direkt gesetzte Texte gehen vor
            o["kern_texte"] = {**(o.get("kern_texte") or {}), "extraktion": prompt}
        res = schritt(text, state, chat=chat, opts=o, audio_b64=audio_b64)
        res["ms"] = round((time.perf_counter() - t0) * 1000)
        return res

    if harness == "frei":
        from .frei import run_frei
        assert chat, "frei braucht ein Modell"
        o = opts or {}
        res = run_frei(text, chat=chat, prompt=prompt, state=state, audio_b64=audio_b64, temperature=temperature,
                       format_text=o.get("format") or None, schema_erzwingen=o.get("schema_erzwingen", True) is not False, opts=o)
        res["ms"] = round((time.perf_counter() - t0) * 1000)
        return res

    if harness == "fallwahl":
        from .fallwahl import run_fallwahl
        assert chat, "fallwahl braucht ein Modell"
        res = run_fallwahl(text, chat=chat, prompt=prompt, state=state, audio_b64=audio_b64, temperature=temperature, opts=opts)
        res["ms"] = round((time.perf_counter() - t0) * 1000)
        return res

    if harness == "regex":
        raw = rules_extract.extract(text)
        res["felder_roh"] = raw
        fields = _merge(state, {k: v["wert"] for k, v in raw.items() if v})

    elif harness == "direct":
        assert chat, "direct braucht ein Modell"
        out = chat([{"role": "system", "content": prompt}, {"role": "user", "content": text}],
                   json_schema=DIRECT_SCHEMA, temperature=temperature, audio_b64=audio_b64)
        res["llm_roh"].append(out)
        try:
            d = _parse(out)
            kat = d.get("kategorie")
        except Exception as e:  # noqa: BLE001
            kat, d = None, {"fehler": str(e)}
        res.update(felder=state, kategorie=kat, vorlaeufig=kat or "rot", moeglich=[kat] if kat else [],
                   naechstes_feld=None, frage=None, pfad=[d.get("begruendung", "")],
                   ms=round((time.perf_counter() - t0) * 1000))
        return res

    elif harness in ("extract", "extract_checked"):
        assert chat, f"{harness} braucht ein Modell"
        user = json.dumps({"stand": state, "text": text}, ensure_ascii=False)
        msgs = [{"role": "system", "content": prompt}, {"role": "user", "content": user}]
        schema = field_schema(tree)
        outs = []
        n = samples if harness == "extract_checked" else 1
        for i in range(n):
            raw_out = chat(msgs, json_schema=schema, temperature=temperature if i == 0 else max(temperature, 0.7),
                           audio_b64=audio_b64)
            res["llm_roh"].append(raw_out)
            try:
                outs.append(_parse(raw_out))
            except Exception as e:  # noqa: BLE001
                res["checks"].append({"feld": "-", "check": "json", "ergebnis": "fehler", "detail": str(e)})
        first = outs[0] if outs else {}
        res["felder_roh"] = first
        if harness == "extract":
            new = {k: (v or {}).get("wert") for k, v in first.items() if isinstance(v, dict)}
        else:
            # Bei Audio-Eingabe ohne Transkript kann der Beleg nicht geprüft werden.
            enabled = set(checks_enabled or ["beleg", "bereich", "regel_abgleich", "konsistenz", "asymmetrie", "warnwort"])
            if not text.strip():
                enabled -= {"beleg", "regel_abgleich", "warnwort"}
            new, log = checks.apply_checks(first, text, tree, rule_fields=rules_extract.extract(text) if text else None,
                                           samples=outs[1:], enabled=enabled)
            res["checks"] += log
        fields = _merge(state, new)
    else:
        raise ValueError(f"unbekannter Harness {harness}")

    d = decide(fields, tree)
    res.update(felder=fields, **d.as_dict())
    if harness == "extract_checked" and (not checks_enabled or "warnwort" in checks_enabled):
        w = checks.warnwort_check(text, d.kategorie, d.vorlaeufig, tree)
        if w:
            res["checks"].append(w)
            res["vorlaeufig"] = "rot"
            res["kategorie"] = None
            res["frage"] = res["frage"] or "Warnzeichen erwähnt – bitte Atmung, Puls und Blutung bestätigen."
    res["ms"] = round((time.perf_counter() - t0) * 1000)
    return res
