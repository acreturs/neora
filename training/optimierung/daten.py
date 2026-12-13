"""Testsets aus Supabase holen und feste, stratifizierte Splits bauen (Seed 0).
TriageEdge 2000 -> train 1400 / dev 300 / test 300. Syn-STARTS, TRIAGE, Test 50 DE bleiben reine Testsets."""
import json, os, random
from pathlib import Path
import requests

URL, KEY = os.environ["SUPABASE_URL"], os.environ["SUPABASE_SERVICE_KEY"]
H = {"apikey": KEY, "Authorization": f"Bearer {KEY}"}
D = Path(__file__).resolve().parent / "daten"
D.mkdir(exist_ok=True)


def faelle(name):
    ts = requests.get(f"{URL}/rest/v1/testsets", headers=H, params={"name": f"eq.{name}", "select": "id"}).json()[0]["id"]
    out, off = [], 0
    while True:
        t = requests.get(f"{URL}/rest/v1/cases", headers={**H, "Range": f"{off}-{off+999}"},
                         params={"testset_id": f"eq.{ts}", "select": "id,text,expected_category,expected_fields,source",
                                 "order": "created_at"}).json()
        out += t
        if len(t) < 1000:
            return out
        off += 1000


def schreibe(name, rows):
    (D / f"{name}.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows))
    print(name, len(rows), {k: sum(r["expected_category"] == k for r in rows) for k in ("rot", "gelb", "gruen", "schwarz")})


te = faelle("TriageEdge (EN, 2000 Fälle)")
rnd = random.Random(0)
tr, dv, tst = [], [], []
for k in ("rot", "gelb", "gruen", "schwarz"):
    g = [r for r in te if r["expected_category"] == k]
    rnd.shuffle(g)
    a, b = int(len(g) * 0.7), int(len(g) * 0.85)
    tr += g[:a]; dv += g[a:b]; tst += g[b:]
for x in (tr, dv, tst):
    rnd.shuffle(x)
schreibe("te-train", tr); schreibe("te-dev", dv); schreibe("te-test", tst)
schreibe("synstarts", faelle("Syn-STARTS (EN, 100 Fälle)"))
schreibe("triagebench", faelle("TRIAGE-Benchmark (EN, Erwachsene)"))
schreibe("test50de", faelle("Test 50 DEUTSCH"))
schreibe("smoke", faelle("smoke-de"))
