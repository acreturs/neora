# Briefing: Ideen für eine bessere On-Device-Sprach-Triage (MANV), Nacht-Experimente

## Aufgabe
Sanitäter spricht frei in ein iPhone (offline), App bestimmt Sichtungskategorie nach mSTaRT (rot/gelb/grün/schwarz) und stellt gezielt Rückfragen, bis entscheidbar. Sprache beliebig (Modell erkennt sie, Rückfragen in dieser Sprache).

## Stand
- Modell: MedGemma-2 E4B (Gemma-3n-basiert, multimodal mit Audio), läuft on-device via LiteRT-LM (4.7 GB, iPhone 17 Pro 12 GB RAM). Andere handytaugliche Modelle sind erlaubt (≤ ~5 GB quantisiert, LiteRT-LM oder MLX).
- Methoden (Python, deterministischer Code drumherum):
  - frei: Modell entscheidet selbst, Code prüft nur wörtliche Zitate.
  - fallwahl: flache Falltabelle (G1 grün gehfähig; R1 kritische Blutung; S1 schwarz keine Atmung; R2 AF>30; R3 AF<=30 & kein Radialispuls; R4 befolgt nicht; Y1 sonst gelb). Modell wählt Fall + je Punkt Wert mit wörtlichem Zitat; Code verifiziert Zitate/Zahlen, schließt Fälle aus, entscheidet, fragt den ersten offenen Punkt ab.
  - extract_checked: Felder extrahieren -> deterministischer mSTaRT-Baum.
- Dialog-Simulation: nur erster Satz wird gesagt, ein LLM-Sanitäter beantwortet Rückfragen aus dem vollen Falltext (max 6 Runden).
- Ergebnisse (Test 50 DE, 50 synthetische Fälle, kein schwarz): bester Lauf 92 % (ganzer Text auf einmal), sonst 72–80 %; im Dialogmodus 40–72 %, Untertriage 8–24 %, oft 4–6 Rückfragen pro Fall. Häufige Fehler: gelb↔grün, rot→gelb (verpasste Rote).
- Daten: TriageEdge (2000 EN, synthetisch, rot/gelb/grün), Syn-STARTS (100 EN, validiert, inkl. schwarz), TRIAGE-Benchmark (53 EN), Test 50 DE.

## Ressourcen heute Nacht (~10 h)
- Modal (vLLM, L4..H100), Budget 95 $, Inferenz für beliebige HF-Modelle.
- GPU-Cluster (RTX 3090/4090 24 GB, H200 opportunistisch) für LoRA-Finetuning.
- Großes Modell (Claude Opus) für Datengenerierung, Bewertung, Fehleranalyse.

## Frage
Gib 10–15 konkrete, priorisierte Experiment-Ideen (Hypothese, genaue Umsetzung, erwarteter Effekt, Kosten/Risiko), um Genauigkeit UND vor allem Untertriage im Dialogmodus zu verbessern, bei realistischem Handy-Deployment. Denk an: härtere/realistischere Benchmarks (ohne Leakage), Architektur (Vorschalt-Modell, Extraktion vs. Entscheidung, Self-Consistency, konservative Regeln), Arbeitssprache, Rückfrage-Strategie (wann/was fragen, wann aufhören), Prompt/Instruktionen, Finetuning (Daten, Ziel, Overfitting-Schutz, Export aufs Handy), Modellwahl. Nenne auch Fallstricke und wie man das Ergebnis belastbar (statistisch) gegenüber Baselines belegt. Antworte auf Deutsch, knapp und konkret.
