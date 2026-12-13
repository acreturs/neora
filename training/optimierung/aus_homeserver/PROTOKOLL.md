# PROTOKOLL (festgelegt 2026-12-12 21:05, Runde 1, VOR dem ersten Vergleich)

## 1. Protokollvarianten (Code: `protokoll.py`, Funktion `label(felder, variante)`)

Felder (Feldvektor): `gehfaehig` (bool), `kritische_blutung` (bool, lebensbedrohlich/spritzend),
`atmet` (bool, **nach Freimachen der Atemwege**), `atemfrequenz` (int/min), `radialispuls` (bool),
`befolgt` (bool, einfache Aufforderung), `stridor` (bool, Inhalationstrauma; nur TriageEdge-Variante).

Reihenfolge in allen Varianten: gehfähig → kritische Blutung → Atmung → AF → Radialispuls → befolgt → sonst gelb.

| Variante | gehfähig | krit. Blutung | keine Atmung | AF | Puls fehlt | befolgt nicht | Stridor | sonst |
|---|---|---|---|---|---|---|---|---|
| `mstart2025` | grün | rot | **schwarz** | **<10 oder >30 → rot** | rot | rot | – | gelb |
| `feldkh` (TriageEdge) | grün | rot | **rot** | <10 oder >30 → rot | rot | rot | **rot** | gelb |
| `start` (Syn-STARTS) | grün | – (nicht im Algorithmus) | schwarz | **>30 → rot** (kein <10) | rot (oder Rekap >2 s) | rot | – | gelb |

Begründung:
- `mstart2025`: mSTaRT-Checkliste 2025 (AF < 10 oder > 30 → rot; Atemstillstand nach Freimachen der Atemwege → schwarz).
  Gehfähig wird zuerst geprüft (klassischer mSTaRT-Ablauf), d. h. gehfähig + Blutung = grün. Das ist die
  **Ground Truth des Hard-Bench** (hard-dev, hard-test) und von `smoke`.
- `feldkh`: empirisch aus te-train verifiziert (Regex-Auszählung, Runde 1): alle 474 nicht gehfähigen Fälle ohne
  Rot-Zeichen mit AF 10–30 sind gelb; AF 9 → rot (84×), AF > 30 → rot (118×); "No spontaneous breathing" → rot (18×);
  Stridor → rot (44×); kein schwarz. Gilt für `te-train/dev/test` und `test50de` (deutsche TriageEdge-Adaption,
  z. B. "ohne Spontanatmung" → rot).
- `start`: Syn-STARTS-Labels stammen aus START (US). Wir übernehmen die Labels des Datensatzes unverändert;
  die Pipeline bekommt `variante=start`. `triagebench`: eigene Labels des Datensatzes, Pipeline mit `variante=start`
  (enthält schwarz); Ergebnis dort nur als Fremdtest berichten.

**Jede Pipeline erhält die Variante als Parameter** (`params.variante`, Default per Testset, Tabelle unten), damit die
deterministische Entscheidung zur Label-Logik des Datensatzes passt. Das Modell selbst entscheidet nie die Kategorie
(außer Baseline B0 `direct`, B4-direct).

| Testset | Variante | Rolle |
|---|---|---|
| hard-dev / hard-test | mstart2025 | Entwicklung / **Haupttest** |
| smoke | mstart2025 | Rauchtest |
| te-dev / te-test | feldkh | Entwicklung / Test |
| test50de | feldkh | Entwicklung (klein) |
| synstarts, triagebench | start | Fremdtest (nur Endauswertung) |

## 2. Metriken
- **Primär:** verpasste Rote im Dialogmodus (`dialog: erster_satz`) = Anteil der Fälle mit Label rot, deren
  Endausgabe ≠ rot ist (gelb/grün/schwarz/keine). Endausgabe = `kategorie`, sonst `vorlaeufig` (wie die App).
- Sekundär: Untertriage gesamt (Schwere schwarz < grün < gelb < rot; schwarz-Fehler separat berichten),
  Genauigkeit, Übertriage, Rückfragen pro Fall (Mittel, Median, P95), Anteil offen (Rundenlimit), Latenz (ms_median).
- Statistik: 95-%-KI per **Bootstrap über Familien** (Cluster-Bootstrap, 2000 Züge), gepaarte Differenz zweier
  Systeme auf denselben Fällen per Bootstrap; **McNemar** (exakt, binomial) auf korrekt/falsch bzw. rot-getroffen.
  Werkzeug: `vergleich.py`. Mehrere Vergleiche: explorativ auf Dev, **eine** vorab benannte Hauptvergleichsfrage auf
  Test (bestes System vs. B1 und vs. B0, Holm-korrigiert).
- "Alles rot" darf nicht gewinnen: Übertriage und Genauigkeit stehen immer daneben (Pareto).

## 3. Dialogmodus
- `dialog: erster_satz`: Start mit erstem Satz (te-*) bzw. dem Reveal-Plan-Erstsatz (hard-*).
- Simulator (hard-*): antwortet **nur auf die gestellte Frage** aus der strukturierten Wahrheit; Felder, die laut
  Reveal-Plan "nicht geprüft" sind, beantwortet er mit "nicht geprüft / weiß ich nicht". Für te-* bleibt der
  LLM-Simulator aus `lauf.py` (sieht Volltext) – bekanntes Leck-Risiko, deshalb ist hard-* der Haupttest.
- max. 6 Runden in allen Systemen (gleich für Baselines und Kandidaten).

## 4. Testdaten-Regel
te-test, hard-test, synstarts, triagebench werden bis 06:30 nicht angefasst (auch nicht gelesen/ausgezählt
außer Größe). Splits nach `familie`. Training nur auf te-train (+ daraus/aus eigenen Train-Feldvektoren erzeugt).
