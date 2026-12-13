#!/bin/bash
# Modal-Ausgaben dieser Nacht in $. Bevorzugt der ECHTE Wert aus der Modal-Abrechnung (kosten_echt.txt,
# vom Laptop alle 10 min geschickt: "<unix-zeit> <metered_cost>"), Start war 8.32 $.
# Ist er älter als 40 min (Laptop aus), Schätzung aus gemeldeten /chat-Kosten seit dem letzten echten Wert.
cd ~/triage-nacht
python3 - <<'PY'
import json, pathlib, time
START = 8.32
e = pathlib.Path("kosten_echt.txt")
k = pathlib.Path("kosten.jsonl")
rows = [json.loads(z) for z in k.read_text().splitlines() if z.strip()] if k.exists() else []
if e.exists():
    t, wert = e.read_text().split()[:2]
    t, wert = float(t), float(wert)
    nachher = sum(r.get("usd", 0) for r in rows if r.get("t", 0) > t)
    print(round(wert - START + nachher * 1.2, 2))
else:
    print(round(sum(r.get("usd", 0) for r in rows) * 1.2, 2))
PY
