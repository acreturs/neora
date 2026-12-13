"""Experiment-Runner für die Nacht. Nutzt die Python-Logik aus core/ lokal und ruft Modelle über
Modal /chat auf (kein Deploy nötig). Jede Architektur ist eine Pipeline-Funktion.

  python lauf.py --cfg configs/x.json --set hard-dev [--n 100] [--label name]

cfg (JSON): {"pipeline": "core"|"<modul in pipelines/>", "harness": "fallwahl", "model": "medgemma-e4b",
             "prompt_file": "...", "instruktionen": "...", "params": {...}, "dialog": "erster_satz"|"ganz",
             "max_runden": 6, "sim_model": "medgemma-e4b"}
Ergebnis: ergebnisse/<label>.jsonl (pro Fall) + Zeile in ergebnisse.jsonl (Metriken, 95%-KI, Kosten)."""
from __future__ import annotations

import argparse, importlib, json, os, random, sys, threading, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests

HIER = Path(__file__).resolve().parent
sys.path.insert(0, str(HIER / "core") if (HIER / "core").exists() else str(HIER.parent / "core"))
sys.path.insert(0, str(HIER))
from triage_core import run as core_run  # noqa: E402
from triage_core.dialog import erster_satz, simuliere  # noqa: E402
from triage_core.metrics import summarize, SEV  # noqa: E402

API = os.environ.get("TRIAGE_API_URL", "https://<modal-workspace>--triage-lab-api.modal.run")
KEY = os.environ["TRIAGE_API_KEY"]
KOSTEN = HIER / "kosten.jsonl"
_lock = threading.Lock()

SIM_PROMPT = """Du bist ein Sanitäter bei einer Sichtung. Das ist die vollständige Beschreibung deines Patienten:
---
{fall}
---
Die Triage-App stellt dir eine Frage. Antworte kurz und gesprochen (ein Satz) in der Sprache der Frage, NUR mit
Informationen aus der Beschreibung. Steht die Antwort nicht in der Beschreibung, antworte genau: Weiß ich nicht."""


def budget_ok() -> bool:
    f = HIER / "STOP"
    return not f.exists()


def chat_raw(model: str, system: str, user: str, schema=None, temperature=0.0, max_tokens=700, label="") -> str:
    """Ein Modellaufruf über Modal /chat, mit Wiederholung bei Netz-/Kaltstartfehlern. Kosten werden geloggt."""
    if not budget_ok():
        raise RuntimeError("Budget-Stopp (Datei STOP vorhanden)")
    body = {"model": model, "system": system, "user": user, "temperature": temperature, "max_tokens": max_tokens}
    if schema:
        body["json_schema"] = schema
    for versuch in range(4):
        try:
            r = requests.post(API + "/chat", json=body, headers={"Authorization": f"Bearer {KEY}"}, timeout=600)
            if r.status_code >= 500:
                raise RuntimeError(f"{r.status_code}: {r.text[:300]}")
            r.raise_for_status()
            d = r.json()
            with _lock, KOSTEN.open("a") as f:
                f.write(json.dumps({"t": time.time(), "usd": d.get("cost_usd", 0), "model": model, "label": label}) + "\n")
            return d["content"]
        except Exception as e:  # noqa: BLE001
            if versuch == 3:
                raise
            time.sleep(10 * (versuch + 1))
            last = e  # noqa: F841
    raise RuntimeError("unerreichbar")


def mache_chat(model: str, cfg: dict, label: str):
    """Liefert chat(messages, json_schema=, temperature=, audio_b64=) im Format, das core erwartet."""
    mt = int((cfg.get("params") or {}).get("max_tokens", 700))

    def chat(messages, json_schema=None, temperature=0.0, audio_b64=None):
        system = "\n\n".join(m["content"] for m in messages if m["role"] == "system")
        user = "\n\n".join(m["content"] if isinstance(m["content"], str) else json.dumps(m["content"])
                           for m in messages if m["role"] != "system")
        return chat_raw(model, system, user, json_schema, temperature, mt, label)
    return chat


def lade_set(name: str) -> list[dict]:
    p = HIER / "daten" / f"{name}.jsonl"
    return [json.loads(z) for z in p.read_text().splitlines() if z.strip()]


def core_schritt(cfg: dict, chat):
    prompt = Path(cfg["prompt_file"]).read_text() if cfg.get("prompt_file") else cfg.get("prompt", "")
    if cfg.get("instruktionen"):
        prompt = prompt.rstrip() + "\n\nZusätzliche Anweisungen:\n" + cfg["instruktionen"]
    p = dict(cfg.get("params") or {})
    p["_teile"] = {"grundprompt": prompt, "instruktionen": cfg.get("instruktionen", ""), "hintergrund": ""}

    def schritt(text, state):
        return core_run(cfg["harness"], text, chat=chat, prompt=prompt, state=state,
                        samples=int(p.get("samples", 1)), temperature=float(p.get("temperature", 0)), opts=p)
    return schritt


def bootstrap(rows, key, n=1000, seed=0):
    rnd = random.Random(seed)
    vals = []
    for _ in range(n):
        s = [rows[rnd.randrange(len(rows))] for _ in rows]
        vals.append(summarize(s)[key])
    vals.sort()
    return [round(vals[int(0.025 * n)], 4), round(vals[int(0.975 * n)], 4)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cfg", required=True)
    ap.add_argument("--set", required=True)
    ap.add_argument("--n", type=int, default=0)
    ap.add_argument("--label", default="")
    ap.add_argument("--threads", type=int, default=24)
    a = ap.parse_args()
    cfg = json.loads(Path(a.cfg).read_text())
    label = a.label or Path(a.cfg).stem + "@" + a.set
    faelle = lade_set(a.set)
    if a.n:
        faelle = faelle[: a.n]
    chat = mache_chat(cfg.get("model", "medgemma-e4b"), cfg, label)
    sim_model = cfg.get("sim_model", "medgemma-e4b")
    if cfg.get("pipeline", "core") == "core":
        schritt_fabrik = lambda: core_schritt(cfg, chat)  # noqa: E731
    else:
        mod = importlib.import_module("pipelines." + cfg["pipeline"])
        schritt_fabrik = lambda: mod.fabrik(cfg, lambda m: mache_chat(m, cfg, label), chat_raw)  # noqa: E731
    out_f = HIER / "ergebnisse" / f"{label}.jsonl"
    out_f.parent.mkdir(exist_ok=True)
    t0 = time.time()

    def arbeit(c):
        schritt = schritt_fabrik()
        start = erster_satz(c["text"]) if cfg.get("dialog", "erster_satz") == "erster_satz" else c["text"]

        def antwort_fn(frage, _c=c):
            if not frage:
                return None
            x = chat_raw(sim_model, SIM_PROMPT.replace("{fall}", _c["text"]), frage, None, 0, 120, label + "/sim").strip()
            return None if not x or "weiß ich nicht" in x.lower() else x
        try:
            if cfg.get("dialog", "erster_satz") == "aus":
                o = schritt(c["text"], {})
                o["rueckfragen"] = 0
            else:
                o = simuliere(schritt, start, c.get("expected_fields"), max_runden=int(cfg.get("max_runden", 6)),
                              antwort_fn=antwort_fn)
            f = False
        except Exception as e:  # noqa: BLE001
            o, f = {"fehler": str(e)[:500]}, True
        zeile = {"id": c.get("id"), "erwartet": c["expected_category"], "ergebnis": o.get("kategorie"),
                 "vorlaeufig": o.get("vorlaeufig"), "rueckfragen": o.get("rueckfragen"), "fehler": f,
                 "ms": o.get("ms", 0), "dialog": o.get("dialog"), "text": c["text"][:400],
                 "fehlertext": o.get("fehler")}
        with _lock, out_f.open("a") as fh:
            fh.write(json.dumps(zeile, ensure_ascii=False) + "\n")
        return zeile

    out_f.unlink(missing_ok=True)
    with ThreadPoolExecutor(a.threads) as ex:
        rows = list(ex.map(arbeit, faelle))
    ok = [r for r in rows if not r["fehler"]]
    m = summarize(ok) if ok else {"n": 0}
    if ok:
        m["ki95_genauigkeit"] = bootstrap(ok, "genauigkeit")
        m["ki95_untertriage"] = bootstrap(ok, "untertriage")
        rq = [r["rueckfragen"] for r in ok if r.get("rueckfragen") is not None]
        m["rueckfragen_pro_fall"] = round(sum(rq) / max(1, len(rq)), 2)
    m["fehler"] = len(rows) - len(ok)
    kosten = sum(json.loads(z)["usd"] for z in KOSTEN.read_text().splitlines()
                 if z.strip() and json.loads(z).get("label", "").startswith(label)) if KOSTEN.exists() else 0
    zus = {"label": label, "set": a.set, "cfg": cfg, "metrics": m, "kosten_usd": round(kosten, 3),
           "dauer_s": round(time.time() - t0), "zeit": time.strftime("%Y-%m-%d %H:%M")}
    with (HIER / "ergebnisse.jsonl").open("a") as fh:
        fh.write(json.dumps(zus, ensure_ascii=False) + "\n")
    print(json.dumps({k: m.get(k) for k in ("n", "genauigkeit", "ki95_genauigkeit", "untertriage", "ki95_untertriage",
                                             "rot_verpasst", "rot_gesamt", "rueckfragen_pro_fall", "fehler")}
                     | {"kosten_usd": zus["kosten_usd"], "dauer_s": zus["dauer_s"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
