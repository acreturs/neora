"""Wertet die Methode „kern“ lokal auf einem der Dialog-Testsets aus – ohne Cloud.

Jeder Fall läuft als Gespräch: erster Satz des Sanitäters, danach beantwortet ein Simulator jede Rückfrage der App
aus den hinterlegten Antworten des Falls (core/triage_core/sim_hard.py). Gezählt werden Genauigkeit,
verpasste Rote (rot → andere Kategorie) und Rückfragen pro Fall.

  python training/eval_lokal.py --set hard-dev --n 40          # Stichprobe
  python training/eval_lokal.py --set hard-test                # ganzes Testset (250 Fälle)
  python training/eval_lokal.py --set hard-dev --demo          # mit den gelockerten Demo-Schaltern

Das Sprachmodell kommt wie beim Backend über LLM_BASE_URL / LLM_MODEL (Standard: Ollama, gemma4:e4b).
"""
from __future__ import annotations

import argparse
import json
import os
import random
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "core"))
from triage_core import run  # noqa: E402
from triage_core.sim_hard import simuliere_hard  # noqa: E402

LLM_BASE_URL = os.environ.get("LLM_BASE_URL", "http://127.0.0.1:11434/v1").rstrip("/")
LLM_MODEL = os.environ.get("LLM_MODEL", "gemma4:e4b")
STANDARD = {"politik": "wert", "rot_kurz": False, "sammel_k": 3, "zahl_fix": True, "max_runden": 6, "max_tokens": 600,
            "polaritaet": False, "puls_streng": True, "temperature": 0, "verifiziere": True, "fragekontext": True,
            "verify_alarm": True, "verify_sammel": False, "geh_konsistenz": True}


def demo_schalter() -> dict:
    """Dieselben Überschreibungen wie in demo/src/lib/kernTexte.ts (eine Quelle: die Datei der Website)."""
    src = (ROOT / "demo" / "src" / "lib" / "kernTexte.ts").read_text(encoding="utf-8")
    m = re.search(r"export const KERN_TEXTE = (\{.*?\}) as const;", src, re.S)
    return {"geh_konsistenz": False, "kern_texte": json.loads(m.group(1)), "alarm_vor_gehen": True, "zahl_ungefaehr": True}


def chat(messages, json_schema=None, temperature=0.0, audio_b64=None):
    payload = {"model": LLM_MODEL, "messages": messages, "temperature": temperature, "max_tokens": 600}
    if json_schema:
        payload["response_format"] = {"type": "json_schema", "json_schema": {"name": "out", "schema": json_schema}}
    r = requests.post(f"{LLM_BASE_URL}/chat/completions", json=payload, timeout=300,
                      headers={"Authorization": f"Bearer {os.environ.get('LLM_API_KEY', 'lokal')}"})
    r.raise_for_status()
    return r.json()["choices"][0]["message"]["content"]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--set", default="hard-dev", help="Datei in training/daten/ ohne .jsonl")
    ap.add_argument("--n", type=int, default=0, help="Stichprobe (0 = alle)")
    ap.add_argument("--demo", action="store_true", help="gelockerte Demo-Schalter verwenden")
    ap.add_argument("--parallel", type=int, default=2)
    ap.add_argument("--aus", default="", help="Ergebnisse je Fall als JSONL schreiben")
    a = ap.parse_args()
    faelle = [json.loads(l) for l in (ROOT / "training" / "daten" / f"{a.set}.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    if a.n:
        random.Random(0).shuffle(faelle)
        faelle = faelle[: a.n]
    opts = {**STANDARD, **(demo_schalter() if a.demo else {})}

    def schritt(text, state):
        return run("kern", text, chat=chat, state=state, opts=opts)

    def einer(c):
        try:
            o = simuliere_hard(schritt, c)
            return {"id": c["id"], "sprache": c.get("sprache"), "soll": c["expected_category"], "ist": o.get("kategorie"),
                    "rueckfragen": o["rueckfragen"]}
        except Exception as e:  # noqa: BLE001
            return {"id": c["id"], "sprache": c.get("sprache"), "soll": c["expected_category"], "ist": None, "rueckfragen": 0, "fehler": str(e)[:200]}

    t0 = time.time()
    erg = []
    with ThreadPoolExecutor(a.parallel) as ex:
        for i, r in enumerate(ex.map(einer, faelle), 1):
            erg.append(r)
            print(f"\r{i}/{len(faelle)}", end="", flush=True)
    print()
    n = len(erg)
    richtig = sum(r["ist"] == r["soll"] for r in erg)
    rote = [r for r in erg if r["soll"] == "rot"]
    verpasst = sum(r["ist"] not in ("rot", None) for r in rote)
    offen = sum(r["ist"] is None for r in erg)
    print(f"Set {a.set} · {n} Fälle · Modell {LLM_MODEL} · {'Demo-Schalter' if a.demo else 'Standard'}")
    print(f"Genauigkeit        {richtig / n:.3f}  ({richtig}/{n})")
    print(f"Verpasste Rote     {verpasst}/{len(rote)}")
    print(f"Ohne Ergebnis      {offen}")
    print(f"Rückfragen je Fall {sum(r['rueckfragen'] for r in erg) / n:.2f}")
    print(f"Dauer              {time.time() - t0:.0f} s")
    fehler = [r for r in erg if r.get("fehler")]
    if fehler:
        print(f"Fehler in {len(fehler)} Fällen, z. B.: {fehler[0]['fehler']}")
    if a.aus:
        Path(a.aus).write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in erg) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
