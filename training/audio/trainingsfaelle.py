"""Neue Trainingsfälle (eigene Familien T…, kein Überlapp mit hard-*/hard2-*) in 12 Sprachen erzeugen.

1. Wahrheit ziehen (Code): Befunde so, dass alle mSTaRT-Pfade vorkommen; Label = protokoll.label (deterministisch).
   Je Befund: im ersten Satz genannt oder erst auf Nachfrage (wie `reveal` in den hard-Sets).
2. Formulieren (Modell, Modal-vLLM über die deployte App triage-lab): erster Satz + Antwort je Befund, in der
   Fallsprache, gesprochen, mit Stilmitteln (Korrektur, Zahlwort, „8 in 15 Sekunden“, Fachbegriffe auf Englisch …).
3. Gegenprüfen (Modell, zweiter Aufruf mit festem JSON-Schema): Liest ein unabhängiger Durchgang aus Text und
   Antworten genau die gezogenen Befunde? Nur Fälle, die passen, kommen in den Trainingssatz.

Aufruf:  python3 audio/trainingsfaelle.py --anzahl 1900 --aus audio/daten/train.jsonl
         (braucht `modal` lokal; die GPU läuft in der App triage-lab, ein Container, 32 Anfragen parallel)
"""
from __future__ import annotations

import argparse
import json
import random
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import modal

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "core"))
from triage_core.protokoll import label  # noqa: E402

FELDER = ["gehfaehig", "kritische_blutung", "atmet", "atemfrequenz", "radialispuls", "befolgt"]
SPRACHEN = {"de": 0.17, "en": 0.09, "pl": 0.074, "it": 0.074, "fr": 0.074, "es": 0.074, "pt": 0.074, "tr": 0.074,
            "ru": 0.074, "uk": 0.074, "ar": 0.074, "fa": 0.074}
NAMEN = {"de": "German", "en": "English", "pl": "Polish", "it": "Italian", "fr": "French", "es": "Spanish",
         "pt": "Portuguese", "tr": "Turkish", "ru": "Russian", "uk": "Ukrainian", "ar": "Arabic (colloquial Levantine or Egyptian)",
         "fa": "Persian (Farsi)"}
STILE = [
    "ASR-like: all lowercase, no punctuation, filler words (uh, um, also), one harmless misrecognised word",
    "calm and structured like a trained paramedic, short sentences",
    "stressed and hurried, broken sentences, background chatter mentioned",
    "self-correction: states one finding wrongly first, then corrects it ('no wait, ...'); the corrected value is the truth",
    "breathing rate given as a count over 15 or 30 seconds (e.g. '9 in 15 seconds'), not per minute",
    "numbers spoken as words, not digits",
    "mixes in English medical terms (radial pulse, breathing, bleeding) inside the other language",
    "double or tricky negation that still clearly states the value",
    "mentions another nearby patient briefly; only facts about THIS patient count",
    "very terse, telegram style",
    "rambling, describes injuries and the scene at length before the findings",
]
FALLEN = [
    "looks dramatic (lots of blood on clothes, screaming) but the facts are as given",
    "looks calm and quiet but the facts are as given",
    "injury described in detail (burn, fracture, amputation, crush) without changing the given facts",
    "",
    "",
]
ALTER = ["child about 6", "teenager", "young woman", "young man", "woman about 40", "man about 50", "elderly woman", "elderly man"]


def ziehe_wahrheit(r: random.Random) -> dict:
    """Befunde mit realistischer Verteilung über alle Pfade."""
    if r.random() < 0.25:  # gehfähig -> grün
        return {"gehfaehig": True, "kritische_blutung": r.random() < 0.05, "atmet": True,
                "atemfrequenz": r.randint(12, 26), "radialispuls": True, "befolgt": True}
    f = {"gehfaehig": False, "kritische_blutung": False, "atmet": True, "atemfrequenz": r.randint(12, 28),
         "radialispuls": True, "befolgt": True}
    weg = r.random()
    if weg < 0.15:
        f["kritische_blutung"] = True
        f["atemfrequenz"] = r.randint(14, 34)
        f["radialispuls"] = r.random() < 0.5
    elif weg < 0.27:  # schwarz
        f.update(atmet=False, atemfrequenz=0, radialispuls=False, befolgt=False)
    elif weg < 0.45:  # AF-Grenzen
        f["atemfrequenz"] = r.choice([r.randint(4, 9), r.randint(31, 44), 10, 30, 9, 31])
    elif weg < 0.6:
        f["radialispuls"] = False
    elif weg < 0.75:
        f["befolgt"] = False
    return f


def ziehe_fall(i: int, r: random.Random) -> dict:
    sprache = r.choices(list(SPRACHEN), weights=list(SPRACHEN.values()))[0]
    wahr = ziehe_wahrheit(r)
    reveal = {k: ("erster_satz" if r.random() < 0.55 else "nachfrage") for k in FELDER}
    if all(v == "nachfrage" for v in reveal.values()):
        reveal[r.choice(FELDER)] = "erster_satz"
    return {"id": f"T{i:04d}-0", "familie": f"T{i:04d}", "sprache": sprache, "expected_fields": wahr,
            "expected_category": label(wahr, "mstart2025"), "reveal": reveal, "stil": r.choice(STILE),
            "falle": r.choice(FALLEN), "person": r.choice(ALTER), "kurz_anteil": r.random() < 0.35}


def wert_text(k: str, v) -> str:
    return {
        "gehfaehig": "can walk on their own" if v else "cannot walk",
        "kritische_blutung": "has life-threatening / spurting bleeding" if v else "has NO life-threatening bleeding",
        "atmet": "is breathing" if v else "is NOT breathing (even after opening the airway)",
        "atemfrequenz": f"breathing rate {v} per minute" if v else "breathing rate 0 (not breathing)",
        "radialispuls": "radial (wrist) pulse is palpable" if v else "NO radial (wrist) pulse palpable",
        "befolgt": "follows commands (squeezes hand on request)" if v else "does NOT follow commands",
    }[k]


SCHREIB_SYS = """You write realistic SPOKEN utterances of a paramedic during mass-casualty triage, for a speech dataset.
Write ONLY in the requested language, as people really speak it (colloquial, no translation feel).
Return JSON {"text": "...", "antworten": {"<finding>": "..."}}.
- "text": what the paramedic says first about this ONE patient. It must state EXACTLY the findings listed under
  FIRST and must NOT mention or hint at any other finding (do not say anything about the others at all).
- "antworten": for EVERY finding listed under ALL, one short spoken answer to the app's follow-up question about
  that finding, clearly stating its value. Do not name other findings in an answer."""

PRUEF_SYS = """You check a triage dataset item. Read the paramedic's text and answers (any language).
Findings and their meaning:
- gehfaehig: the patient CAN WALK on their own. "ja" = can walk, "nein" = cannot walk / lying / carried.
- kritische_blutung: life-threatening or spurting bleeding. "ja" = there is such bleeding, "nein" = there is none.
- atmet: "ja" = is breathing, "nein" = is not breathing.
- atemfrequenz: breaths per minute as integer (convert counts over 15/30 seconds and number words); null if not stated.
- radialispuls: "ja" = radial/wrist pulse palpable, "nein" = no radial pulse.
- befolgt: "ja" = follows commands (e.g. squeezes hand on request), "nein" = does not follow commands.
IMPORTANT: "ja"/"nein" is the VALUE of the finding, not whether it is mentioned. "Cannot walk" is gehfaehig = "nein".
Use "nicht_gesagt" only if the value is not stated or implied at all. If the speaker corrects themselves, the last statement counts.
Return for "text" the values the text states, and for "antworten" the value each answer states for its own finding."""


def schreib_aufgabe(c: dict) -> str:
    erst = [k for k in FELDER if c["reveal"][k] == "erster_satz"]
    zeilen = [f"Language: {NAMEN[c['sprache']]}", f"Patient: {c['person']}", f"Style of the first utterance: {c['stil']}"]
    if c["falle"]:
        zeilen.append(f"Scene detail: {c['falle']}")
    zeilen.append("FIRST (state exactly these in 'text'):")
    zeilen += [f"- {k}: {wert_text(k, c['expected_fields'][k])}" for k in erst]
    zeilen.append("ALL (one answer each in 'antworten'):")
    zeilen += [f"- {k}: {wert_text(k, c['expected_fields'][k])}" for k in FELDER]
    if c["kurz_anteil"]:
        zeilen.append("Make about half of the answers very short (just yes/no in the language, or just the number).")
    return "\n".join(zeilen)


def schema_schreiben() -> dict:
    return {"type": "object", "properties": {
        "text": {"type": "string"},
        "antworten": {"type": "object", "properties": {k: {"type": "string"} for k in FELDER}, "required": FELDER}},
        "required": ["text", "antworten"]}


def schema_pruefen() -> dict:
    jn = {"enum": ["ja", "nein", "nicht_gesagt"]}
    af = {"anyOf": [{"type": "integer"}, {"type": "null"}]}
    befunde = {"type": "object", "properties": {k: (af if k == "atemfrequenz" else jn) for k in FELDER}, "required": FELDER}
    return {"type": "object", "properties": {"text": befunde, "antworten": befunde}, "required": ["text", "antworten"]}


def passt(c: dict, p: dict) -> tuple[bool, str]:
    wahr = c["expected_fields"]

    def ok(k, v):
        if k == "atemfrequenz":
            return v == wahr[k] or (wahr[k] == 0 and v in (0, None))
        return v == ("ja" if wahr[k] else "nein")
    for k in FELDER:
        tv = (p.get("text") or {}).get(k)
        if c["reveal"][k] == "erster_satz" and not ok(k, tv):
            return False, f"text {k}={tv}"
        if c["reveal"][k] == "nachfrage" and tv not in ("nicht_gesagt", None) and not ok(k, tv):
            # Andeutungen, die zur Wahrheit passen („liegt am Boden“), sind ok; ein falscher Wert nicht
            return False, f"text widerspricht {k}={tv}"
        av = (p.get("antworten") or {}).get(k)
        if not ok(k, av):
            return False, f"antwort {k}={av}"
    return True, ""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--anzahl", type=int, default=1900)
    ap.add_argument("--aus", default=str(ROOT / "audio" / "daten" / "train.jsonl"))
    ap.add_argument("--modell", default="Qwen/Qwen3-32B")
    ap.add_argument("--gpu", default="A100-80GB")
    ap.add_argument("--start", type=int, default=1)
    a = ap.parse_args()

    cls = modal.Cls.from_name("triage-lab", {"A100-80GB": "LLM_A100", "H100": "LLM_H100", "L40S": "LLM_L40S"}[a.gpu])
    llm = cls(model_id=a.modell)

    def chat(system, user, schema, temp, max_tokens=1200):
        out = llm.chat.remote({"messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
                               "temperature": temp, "max_tokens": max_tokens, "chat_template_kwargs": {"enable_thinking": False},
                               "response_format": {"type": "json_schema", "json_schema": {"name": "out", "schema": schema}}})
        s = out["choices"][0]["message"]["content"]
        return json.loads(s[s.find("{"): s.rfind("}") + 1])

    r = random.Random(20261213)
    faelle = [ziehe_fall(i, r) for i in range(a.start, a.start + a.anzahl)]

    def arbeite(c):
        try:
            g = chat(SCHREIB_SYS, schreib_aufgabe(c), schema_schreiben(), 0.9)
            c = {**c, "text": g["text"].strip(), "antworten": {k: v.strip() for k, v in g["antworten"].items()}}
            p = chat(PRUEF_SYS, json.dumps({"text": c["text"], "antworten": c["antworten"]}, ensure_ascii=False),
                     schema_pruefen(), 0.0, 600)
            gut, grund = passt(c, p)
            return {**c, "_ok": gut, "_grund": grund, "_pruefung": p}
        except Exception as e:  # noqa: BLE001
            return {**c, "_ok": False, "_grund": f"fehler {str(e)[:120]}"}

    aus = Path(a.aus)
    aus.parent.mkdir(parents=True, exist_ok=True)
    verworfen = aus.with_name(aus.stem + "_verworfen.jsonl")
    n_ok = 0
    with ThreadPoolExecutor(32) as ex, open(aus, "w", encoding="utf-8") as fo, open(verworfen, "w", encoding="utf-8") as fv:
        for i, c in enumerate(ex.map(arbeite, faelle), 1):
            if c.pop("_ok"):
                n_ok += 1
                c.pop("_grund"); c.pop("_pruefung", None)
                c["source"] = f"train-audio ({a.modell}, geprüft; Label per protokoll.py mstart2025)"
                fo.write(json.dumps(c, ensure_ascii=False) + "\n")
            else:
                fv.write(json.dumps(c, ensure_ascii=False) + "\n")
            if i % 50 == 0:
                print(f"{i}/{len(faelle)} – behalten {n_ok}", flush=True)
    print(f"fertig: {n_ok} von {len(faelle)} behalten -> {aus}")


if __name__ == "__main__":
    main()
