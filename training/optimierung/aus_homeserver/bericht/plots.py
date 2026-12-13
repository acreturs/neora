"""Diagramme für BERICHT.md. Aufruf: bericht/venv/bin/python bericht/plots.py [--modus dev|test]
dev: Labels aus der Entwicklung (hard-dev); test: end-<cfg>@hard-test (nach Endauswertung).
Schreibt bericht/pareto_<modus>.png, bericht/modelle.png, bericht/ablation.png. Nimmt je Label den letzten Eintrag."""
import argparse, json
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HIER = Path(__file__).resolve().parents[1]
ap = argparse.ArgumentParser(); ap.add_argument("--modus", default="dev"); a = ap.parse_args()
R = {}
for l in open(HIER / "ergebnisse.jsonl"):
    r = json.loads(l); R[r["label"]] = r["metrics"]

def m(lab):
    return R.get(lab)

FARBE = {"kern": "#1b6ca8", "base": "#9a9a9a"}
if a.modus == "dev":
    SYSTEME = {"kern-v5": "r4-kern-v4-g4e4b-puls@hard-dev", "kern-v5 int4": "r4-kern-v5-qat@hard-dev",
               "kern-v4 MedGemma": "r2-kern-v4@hard-dev", "B0 dialog": "r1-b0-direct-dialog@hard-dev",
               "B0 ganz": "r1-b0-direct-ganz@hard-dev", "B1 App": "r1-base-fallwahl@hard-dev",
               "B2 Team": "r1-b2-team-frei@hard-dev", "B3 Regex": "r1-b3-regex@hard-dev",
               "B4 Qwen3-32B dialog": "r5-b4-q32b-direct-dialog@hard-dev", "B4 Qwen3-32B ganz": "r5-b4-q32b-direct-ganz@hard-dev"}
    titel = "hard-dev (172 Fälle, 78 rot) – Entwicklung, explorativ"
else:
    cfg = {"kern-v5": "kern-v5", "kern-v5 int4": "kern-v5-qat", "kern-v4 MedGemma": "kern-v4",
           "B0 dialog": "b0-direct-dialog", "B0 ganz": "b0-direct-ganz", "B1 App": "base-fallwahl",
           "B2 Team": "b2-team-frei", "B3 Regex": "b3-regex", "B4 Qwen3-32B dialog": "b4-q32b-direct-dialog",
           "B4 Qwen3-32B ganz": "b4-q32b-direct-ganz"}
    SYSTEME = {k: f"end-{v}@hard-test" for k, v in cfg.items()}
    titel = "hard-test (Haupttest, einmalig ausgewertet)"

# 1) Pareto: verpasste Rote vs. Übertriage, Punktgröße = Rückfragen
fig, ax = plt.subplots(figsize=(7.5, 5))
for name, lab in SYSTEME.items():
    x = m(lab)
    if not x:
        print("fehlt:", lab); continue
    rv = x["rot_verpasst"] / max(1, x["rot_gesamt"]) * 100
    ue = x["uebertriage"] * 100
    kern = name.startswith("kern")
    ax.scatter(ue, rv, s=40 + 60 * x["rueckfragen_pro_fall"], color=FARBE["kern" if kern else "base"],
               alpha=0.85, edgecolor="black", linewidth=0.5)
    ax.annotate(f"{name} ({x['genauigkeit']:.2f})", (ue, rv), textcoords="offset points", xytext={"kern-v5 int4": (8, -12), "kern-v4 MedGemma": (8, 8)}.get(name, (6, 4)), fontsize=8)
ax.set_xlabel("Übertriage (%)"); ax.set_ylabel("verpasste Rote (% der roten Fälle)")
ax.set_title(titel + "\nPunktgröße = Rückfragen/Fall, Klammer = Genauigkeit", fontsize=10)
ax.grid(alpha=0.3); fig.tight_layout(); fig.savefig(HIER / f"bericht/pareto_{a.modus}.png", dpi=160)

# 2) Modellvergleich in derselben Architektur (hard-dev)
MOD = [("Gemma-4-E4B", "r3-kern-v4-g4e4b@hard-dev"), ("MedGemma-2-E4B", "r2-kern-v4@hard-dev"),
       ("Qwen3.5-4B", "r3-kern-v4-q4b@hard-dev"), ("Qwen3.5-4B FT", "r6-kern-v4-ft-q4b@hard-dev"),
       ("Gemma-4-E2B", "r3-kern-v4-g4e2b@hard-dev"), ("Gemma-4-E2B FT", "r5-kern-v4-ft-g4e2b@hard-dev"),
       ("Ministral-3-3B", "r3-kern-v4-m3b@hard-dev"), ("Phi-4-mini", "r3-kern-v4-phi4m@hard-dev"),
       ("Qwen3-14B (kein Handy)", "r3-kern-v4-q14b@hard-dev"),
       ("Qwen3-32B direct ganz", "r5-b4-q32b-direct-ganz@hard-dev"), ("MedGemma-2-E4B direct ganz", "r1-b0-direct-ganz@hard-dev")]
MOD = [(n, l) for n, l in MOD if m(l)]
fig, ax = plt.subplots(figsize=(7.5, 4.8))
ys = range(len(MOD))
acc = [m(l)["genauigkeit"] for _, l in MOD]
lo = [m(l)["genauigkeit"] - m(l)["ki95_genauigkeit"][0] for _, l in MOD]
hi = [m(l)["ki95_genauigkeit"][1] - m(l)["genauigkeit"] for _, l in MOD]
farben = [FARBE["base"] if "direct" in n else FARBE["kern"] for n, _ in MOD]
ax.barh(list(ys), acc, xerr=[lo, hi], color=farben, capsize=3)
for y, (n, l) in zip(ys, MOD):
    x = m(l); ax.text(0.02, y, f"rot verpasst {x['rot_verpasst']}/{x['rot_gesamt']}", va="center", fontsize=7, color="white")
ax.set_yticks(list(ys)); ax.set_yticklabels([n for n, _ in MOD], fontsize=8); ax.invert_yaxis()
ax.set_xlim(0, 1); ax.set_xlabel("Genauigkeit hard-dev [95-%-KI, Familien-Bootstrap]")
ax.set_title("Modelle in der kern-Architektur (blau) vs. direkt (grau)", fontsize=10)
fig.tight_layout(); fig.savefig(HIER / "bericht/modelle.png", dpi=160)

# 3) Ablationen (Gemma-4-E4B, hard-dev) + Fragekontext bei Kurzantworten
ABL = [("Referenz kern-v4 G4-E4B", "r3-kern-v4-g4e4b@hard-dev"),
       ("ohne Verify (beruhigend)", "r3-kern-v4-g4e4b-ohne-verify@hard-dev"),
       ("ohne Verify (Alarm)", "r3-kern-v4-g4e4b-ohne-verifyalarm@hard-dev"),
       ("ohne Zahl-Fix", "r3-kern-v4-g4e4b-ohne-zahlfix@hard-dev"),
       ("ohne Geh-Konsistenz", "r3-kern-v4-g4e4b-ohne-gehkonsistenz@hard-dev"),
       ("k=1 statt Sammelfrage", "r3-kern-v4-g4e4b-k1@hard-dev"),
       ("Reihenfolge statt Wert", "r3-kern-v4-g4e4b-reihenfolge@hard-dev"),
       ("Kurzantworten: kern-v5", "r6-kern-v5-kurz@hard-dev"),
       ("Kurzantworten: ohne Fragekontext", "r6-kern-v5-kurz-ohne-fragekontext@hard-dev")]
ABL = [(n, l) for n, l in ABL if m(l)]
fig, ax = plt.subplots(figsize=(7.5, 4.5))
ys = range(len(ABL))
ax.barh(list(ys), [m(l)["genauigkeit"] for _, l in ABL], color=[FARBE["kern"]] * len(ABL))
for y, (n, l) in zip(ys, ABL):
    x = m(l); ax.text(m(l)["genauigkeit"] + 0.005, y, f"{x['genauigkeit']:.3f} · rot {x['rot_verpasst']}/78 · RQ {x['rueckfragen_pro_fall']}",
                      va="center", fontsize=7)
ax.set_yticks(list(ys)); ax.set_yticklabels([n for n, _ in ABL], fontsize=8); ax.invert_yaxis()
ax.set_xlim(0.6, 1.12); ax.set_xlabel("Genauigkeit hard-dev")
ax.set_title("Ablationen: je eine Komponente aus", fontsize=10)
fig.tight_layout(); fig.savefig(HIER / "bericht/ablation.png", dpi=160)
print("ok")
