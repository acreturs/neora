# FORSCHUNG – Fragen, Vorregistrierung, Befunde

Angelegt Runde 2 (21:25 UTC). Regeln: Jede Zeile unter „Vorregistrierung“ wird VOR dem Lauf geschrieben und danach
nicht mehr geändert; Ergebnisse kommen in „Befund“ darunter (mit Label in ergebnisse.jsonl). Dev-Set = hard-dev
(172 Fälle / 50 Familien, sha256 in bench/sha256.txt), Dialogmodus `erster_satz`, Variante mstart2025.
Statistik: gepaart auf identischen Fällen, Cluster-Bootstrap über `familie` (2000), exakter McNemar (vergleich.py).
Mehrfachvergleiche: Ablationen sind 5 Tests gegen dieselbe Referenz → Bonferroni-Schwelle 0,01 für „signifikant“;
alles andere ist explorativ und wird so benannt. Auf hard-dev gilt kern als leicht optimistisch (an 20 Fällen debuggt).

## Forschungsfragen
- **F1 Architektur:** Extraktion + Entscheidung im Code (kern) vs. Modell entscheidet (direct/fallwahl/frei).
  Vorläufig (Runde 1): kern +31 Pkt. Genauigkeit vs. B1, p=5e-12 (explorativ auf Dev; Bestätigung nur auf hard-test).
- **F2 Fragepolitik:** Entscheidungswert vs. feste Reihenfolge; Sammelfrage k=3 vs. k=1; Stoppregel.
- **F3 Modellfamilie/Größe:** MedGemma-2 E4B vs. Gemma-4 E2B/E4B, Gemma-3n, Qwen3.5 2B/4B, Ministral-3-3B, Phi-4-mini,
  Llama-3.2-3B in derselben kern-Pipeline; Obergrenze mit großem Modell (B4).
- **F4 Finetuning vs. Prompting:** LoRA (gleiche Daten, gleiches Ziel) für ≥ 3 Familien (Gemma/MedGemma, Qwen, Ministral).
- **F5 Arbeitssprache/Mehrsprachigkeit:** System-Prompt EN vs. DE; Fehler je Fallsprache (de/en/tr/ar/uk/es).
- **F6 Audio direkt vs. Transkript:** nur falls Zeit (Modal /chat nimmt audio_b64; lauf.py reicht es derzeit nicht durch).

## Vorregistrierung
### V5c FT Gemma-4-E4B + MedGemma-2-E4B (Runde 8, 04:12 UTC) – vor jeder Auswertung dieser Modelle
Jobs 34504/34505 wurden 03:40 UTC einmal neu eingereiht (Restart 1), Training 1 Epoche läuft weiter (Schritt 75–80/104
um 04:07). Auswertung wie V5: (i) kern-v4-ft-mg4b vs. r2-kern-v4@hard-dev, kern-v4-ft-g4e4b vs. r3-kern-v4-g4e4b@hard-dev
(Ersetzungsregel: rot verpasst ≤ Basis, Genauigkeit ≥ Basis − 1 Pkt.). (ii) Zusätzlich, weil K1 = kern-v5 (puls_streng):
**configs/kern-v5-ft-g4e4b.json** (nur model getauscht) auf hard-dev + hard2-dev, gepaart gegen r4-kern-v4-g4e4b-puls@hard-dev (= kern-v5) /
r5-kern-v5@hard2-dev. Hypothese: FT verschlechtert nicht (Δ Acc ≥ −1 Pkt., rot verpasst ≤). Entscheidung: Ein FT-Modell
ersetzt K3 nur nach VE-Regel (V5 erfüllt UND hard2-dev ≥ kern-v5) und nur, wenn alle Läufe vor 05:30 UTC fertig sind;
sonst nur explorativ berichtet. K1/K2 werden nicht ersetzt (keine Änderung der Kandidaten nach Dev-Ergebnissen außer
dieser vorab festgelegten K3-Regel).
### V17 Gebündelte Verifikation auf kern-v5 (Runde 7, 03:56 UTC) – Latenz-Empfehlung für die App
configs/kern-v5-vs.json = kern-v5 + verify_sammel (V9-Mechanismus). Läufe hard-dev (172) + hard2-dev (120), gepaart gegen
r4-kern-v4-g4e4b-puls@hard-dev bzw. r5-kern-v5@hard2-dev. Hypothese: rot verpasst 0/78 und 0/59, Genauigkeit ≥ Referenz
− 2 Pkt. auf beiden, Aufrufe/Fall ≤ 4,3. Entscheidung: erfüllt → kern-v5-vs wird als explorative Latenzvariante in die
Endauswertung (hard-test, hard2-test; KEIN Teil der Primärfamilie, kein K4) aufgenommen und im Bericht als
App-Empfehlung „bei Latenzproblemen“ geführt; verfehlt → nicht in die Endauswertung.
### V15b Handy-Artefakt auf hard2-dev (Runde 7, 03:56 UTC) – Machbarkeit, andere Sprachen
Wie V15, aber hard2-dev --n 20 (erste 20 Fälle; Sprachen laut Datei), Label r7-handy-litert-kern-v5@hard2-dev-n20.
Hypothese: 0 technische Fehler, ≥ 19/20 gleiche Kategorie wie r5-kern-v5@hard2-dev auf denselben Fällen, 0 verpasste
Rote. Entscheidung: erfüllt → Handy-Befund gilt auch mehrsprachig (n=20); sonst Fehleranalyse (Constrained Decoding/
Tokenisierung nicht-lateinischer Schrift?).
### V16 Ablationen + Baselines auf hard2-dev (Runde 7, 03:33 UTC) – F1/F2, unabhängig von der Entwicklung
hard2-dev (120 Fälle / 40 Familien, 59 rot) wurde für KEINE Designentscheidung genutzt → ehrlichere Komponentenschätzung
als die hard-dev-Ablationen V6. Referenz r5-kern-v5@hard2-dev (0,992, 0/59). Läufe (Label r7-<cfg>@hard2-dev):
kern-v5-ohne-verify, kern-v5-ohne-verifyalarm, kern-v5-reihenfolge (neue Configs = kern-v5 mit genau einem Schalter),
kern-v5-kurz + kern-v5-kurz-ohne-fragekontext (Kurzantworten), Baselines base-fallwahl (B1), b2-team-frei, b3-regex,
b0-direct-ganz, b4-q32b-direct-dialog/-ganz (bisher auf hard2-dev nur B0 dialog).
Hypothesen: (a) ohne-verify und ohne-verifyalarm verlieren je ≥ 3 Pkt. Genauigkeit (McNemar p < 0,05/4 = 0,0125);
(b) kurz-ohne-fragekontext verliert ≥ 10 Pkt. gegen kern-v5-kurz und verpasst ≥ 2 Rote mehr; (c) reihenfolge ≈ (±2 Pkt.,
RQ +≥0,1); (d) kern-v5 schlägt jede Baseline bei rot verpasst (McNemar, deskriptiv) und Genauigkeit (p < 0,001).
4 Ablationstests → Bonferroni 0,0125. Entscheidung: bestätigt (a)/(b) → Komponentenbeitrag im Bericht mit hard2-dev
als Hauptbeleg der Ablation; nicht bestätigt → Bericht nennt Komponente als „nur auf hard-dev belegt“. Keine Codeänderung.

### VE Endauswertung (Runde 6, 03:15 UTC) – festgelegt VOR jedem Testlauf, läuft ab 05:30 UTC einmal
Kandidaten (max. 3 + Handy-Proxy): **K1 kern-v5** (configs/kern-v5.json, Gemma-4-E4B bf16), **K2 kern-v5-qat**
(QAT-int4, Handy-Proxy), **K3 kern-v4** (MedGemma-2-E4B = gleiches Modell wie B0 → isoliert den Architektureffekt).
K3 wird durch ein FT-Modell ersetzt nur, wenn dieses V5 erfüllt UND auf hard2-dev ≥ kern-v5 (Entscheidung vor 05:30,
hier unter „Befunde“ dokumentiert). Falls V13 erfüllt: kern-v5-lazy zusätzlich als K4 (Latenzvariante), nicht primär.
Baselines: B0 dialog, B0 ganz, B1 base-fallwahl, B2 b2-team-frei, B3 regex, B4 Qwen3-32B direct dialog + ganz
(+ Qwen3-14B dialog/ganz als Zusatz, nicht in der Testfamilie).
**Primärtest** (konfirmatorisch): auf **hard-test** (250 Fälle/75 Familien), Metrik **rot verpasst** (gepaart, exakter
McNemar über rote Fälle), K1 vs. je B0-dialog, B0-ganz, B1, B2, B3, B4-dialog, B4-ganz = 7 Tests, **Holm-korrigiert
α = 0,05**. Hypothese: K1 hat weniger verpasste Rote als jede Baseline (einseitig gerichtet, zweiseitig getestet).
Ko-primär: Genauigkeit K1 vs. dieselben 7 (McNemar korrekt/falsch, Holm). Erwartung: K1 signifikant besser als
B0/B1/B2/B4; gegen B3 (regex, „alles offen = rot“) bei rot verpasst evtl. n.s., aber Genauigkeit klar besser.
**Sekundär** (explorativ, ohne Korrektur, nur KI berichtet): hard2-test (191, 7 neue Sprachen), hard-test-asr (250),
te-test (255, Variante feldkh), synstarts (100), triagebench (53), test50de (50); K2 vs. K1 (int4-Verlust, Äquivalenz-
spanne ±3 Pkt. Genauigkeit), K3 vs. B0 (Architektur bei gleichem Modell); Familien-Metrik (familien.py), Rückfragen,
Untertriage, Übertriage, Aufrufe/Fall, Latenz (ms, nur relativ). Keine Änderung an Code/Configs/Prompts nach dem ersten
Testlauf; technische Fehler (HTTP/Timeout) → Fall einmal neu laufen lassen, Anzahl berichten.
Nachtrag VE (03:25 UTC, vor jedem Testlauf, nach V14): zusätzlich sekundär **hard-test + hard2-test mit knappen
Antworten** (`sim_kurz`) für kern-v5-kurz, kern-v5-qat (+sim_kurz) und base-fallwahl-kurz (B1) – explorativ.
Kosten-Schätzung: 1169 Fälle × ~13 Configs; kern ~6 Aufrufe/Fall auf L4, B4-q32b auf A100-80GB → grob 15–25 $ (Budget ok).

### V15 Handy-Artefakt-Rauchtest (Runde 6, 03:30 UTC) – Machbarkeit
Statt vLLM-bf16/QAT-Proxy das OFFIZIELLE Handy-Artefakt `litert-community/gemma-4-E4B-it-litert-lm/gemma-4-E4B-it.litertlm`
(3,66 GB) mit LiteRT-LM 0.x Python (handy/venv) auf Server-CPU, JSON-Constrained-Decoding (LL_GUIDANCE), sequentielle
Aufrufe; handy/server.py bietet /chat lokal an, lauf.py unverändert (TRIAGE_API_URL). Lauf: kern-v5 auf hard-dev die
ersten 20 Fälle (gleiche wie n20-Läufe). Hypothese: 0 technische Fehler, ≥ 19/20 gleiche Kategorie wie Modal-kern-v5
auf denselben Fällen, 0 verpasste Rote. Sekundär: Sekunden je Aufruf/Fall auf 12-Kern-CPU (nur Obergrenze, Handy-GPU
schneller). Entscheidung: erfüllt → „Handy-Format funktioniert mit dieser Pipeline“ im Bericht; sonst Befund + Ursache.

### V14 Knappe Antworten (Runde 6, 03:20 UTC) – F2/Realismus des Simulators
Bisher antwortet der hard-Simulator in ganzen, selbsterklärenden Sätzen („Nein, er kann nicht gehen“) → Fragekontext
war wirkungslos (V1/V6). Neu `sim_kurz: true` (sim_hard.kurz_antwort): Antwort nur „ja“/„nein“/Zahl in Fallsprache,
bei Sammelfrage kommagetrennt in Fragereihenfolge („nein, ja, 14“); „nicht geprüft“ bleibt wörtlich. Läufe auf hard-dev
(172): kern-v5-kurz, kern-v5-kurz-ohne-fragekontext, kern-v5-kurz-k1 (keine Sammelfrage), B1 base-fallwahl-kurz.
Hypothesen: (a) kern-v5 bleibt robust: rot verpasst ≤ 1/78, Genauigkeit ≥ 0,95. (b) Fragekontext wird jetzt nötig:
ohne-fragekontext verliert ≥ 5 Pkt. Genauigkeit (McNemar p < 0,05, gepaart gegen kern-v5-kurz). (c) Sammelfrage vs. k1:
explorativ (Hypothese: k1 robuster, d. h. höhere Genauigkeit, aber mehr RQ). Primär rot verpasst, sekundär Genauigkeit.
Entscheidung: verfehlt (a) → Fehleranalyse, Fix nur mit Kontrolle auf hard-dev (Normalsimulator) + hard2-dev; bestätigt
(b) → Fragekontext-Befund im Bericht korrigieren. Mehrfachvergleiche: 3 Tests gegen kern-v5-kurz → Bonferroni 0,017.

### V13 Lazy Verify (Runde 6, 03:15 UTC) – Latenz/Handy, Nachfolger von V9
kern-v5 braucht 6,24 Gemma-Aufrufe/Fall auf hard-dev (1074/172, r4-kern-v4-g4e4b-puls) und 6,16 auf hard2-dev (739/120,
r5-kern-v5). Änderung `verify_lazy: true` (configs/kern-v5-lazy.json): ein zu prüfender Wert wird nur dann verifiziert,
wenn er das Label ändern kann (Label mit und ohne Feld gleich und festgelegt → Wert wird VERWORFEN, nicht übernommen –
also nie ein unbestätigter Wert in den Zustand). Hypothese: Aufrufe/Fall ≤ 4,5 auf hard-dev UND hard2-dev, rot verpasst
0/78 und 0/59, Genauigkeit ≥ Referenz − 1 Pkt. auf beiden; RQ-Anstieg ≤ 0,3. Primär rot verpasst, sekundär Aufrufe/Fall.
Entscheidung: alles erfüllt → kern-v5-lazy als K4 in VE und als Latenz-Empfehlung im Bericht; sonst nur Befund.
Erst --n 20 hard-dev, dann 172 + 120, gepaart gegen r4-kern-v4-g4e4b-puls@hard-dev bzw. r5-kern-v5@hard2-dev.
**V13b** (03:10 UTC, vor Ergebnis von V13 eingetragen; n=20 von V13 zeigte nur 5,9 Aufrufe/Fall – Yellow-Fälle brauchen
alle Felder): lazy + gebündelt (`verify_lazy` + `verify_sammel`, configs/kern-v5-lazys.json): Relevanzfilter, dann alle
relevanten Behauptungen eines Zugs in EINEM Aufruf. Hypothese/Kriterium wie V13, aber Aufrufe/Fall ≤ 3,5 auf beiden Sets.
Erfüllen V13 und V13b beide → die mit weniger Aufrufen wird K4.
### V12 Hard-Bench 2 (Runde 5, 02:38 UTC) – Generalisierung, weil hard-dev gesättigt ist
bench_hard2.py: 100 neue Familien (J000…, seed 2025), neue Sprachen fr/pl/ru/fa/it/pt + de, neue Verletzungsmuster/Lagen
(disjunkt zu hard), schwellennahe AF (9/10, 29–31), härtere Stile (indirekt, Hedging, Code-Switching, versteckter Befund,
„N in 30 s“), elliptische Antworten. Gleiche Qualitätssicherung (Opus-Gegenprüfung, Kategoriewort-Filter).
hard2-dev (~160) für Entwicklung, hard2-test (~240) TABU bis Endauswertung (wird dort zusätzliches Testset).
Hypothese (vor jedem Lauf): kern-v5 (Gemma-4-E4B) bleibt auf hard2-dev ≥ 0,95 Genauigkeit und ≤ 2 verpasste Rote;
B0 (MedGemma direct dialog) bleibt ≤ 0,6. Primärmetrik rot verpasst (gepaart kern-v5 vs. kern-v4-MedGemma vs. B0).
Entscheidung: Wenn kern-v5 < 0,95 oder > 2 verpasste Rote → Fehleranalyse auf hard2-dev, Fix nur mit Kontrolle auf
hard-dev (keine Verschlechterung). Wenn erfüllt → Generalisierungsbefund; hard2-test in die Endauswertung.

### V1 Ablationen kern-v2 (Runde 2, 21:27 UTC) – F1/F2
Referenz: `configs/kern-v2.json` (Label r1-kern-v2@hard-dev). Je eine Komponente aus:
| Config | Komponente aus | Hypothese |
|---|---|---|
| kern-v2-ohne-verify | Bestätigungs-Mikroprompt für beruhigende Werte | Untertriage ↑ (≥ +3 Pkt.), rot verpasst ↑ |
| kern-v2-ohne-rotkurz | Rot-Kurzschluss | rot verpasst ≈ gleich, Rückfragen ↑, Übertriage ↓ |
| kern-v2-reihenfolge | Fragepolitik nach Entscheidungswert → Protokollreihenfolge | Rückfragen ↑ (≥ +0,3), Genauigkeit ≈ |
| kern-v2-k1 | Sammelfrage (k=3 → k=1) | Rückfragen ↑ (~ +0,7), Genauigkeit ≈ |
| kern-v2-ohne-fragekontext | App-Frage geht nicht ans Modell | Genauigkeit ↓ (≥ 3 Pkt.), offen ↑ |
Primärmetrik: rot verpasst; sekundär Genauigkeit, Untertriage, Rückfragen. Entscheidungskriterium: Eine Komponente
bleibt in der Gewinnerarchitektur, wenn ihr Entfernen rot verpasst oder Genauigkeit verschlechtert (Punktschätzer) ODER
bei gleicher Güte Rückfragen spart; sie fliegt, wenn Entfernen nichts verschlechtert und Kosten/Latenz spart.

### V2 Modell-Bake-off in kern-v2 (Runde 2) – F3
Gleiche Config wie kern-v2, nur `model` getauscht. Erst n=20 (JSON-Fähigkeit/Fehlerquote), dann volle 172 Fälle für
alle Modelle mit < 10 % technischen Fehlern. Hypothese: MedGemma-2 E4B ≈ Gemma-4 E4B > E2B/2–3B-Modelle; Qwen nur mit
abgeschaltetem Thinking brauchbar. Primärmetrik rot verpasst, sekundär Genauigkeit + Latenz/Kosten.
Entscheidung: Modelle innerhalb 3 Pkt. Genauigkeit vom besten und ≤ gleich vielen verpassten Roten gelten als
gleichwertig → dann gewinnt das kleinere/schnellere (Handy). Top-2–3 gehen ins Finetuning (F4).

### V3 kern-v3 (Runde 2, ~21:30 UTC) – F1, aus Fehleranalyse V1
Fehleranalyse (r2-kern-v2-ohne-rotkurz, 12 Fehler): 6× erfundene „kritische Blutung“ (Amputation, Splitter,
blutverschmierte Kleidung → Alarmwert ohne Gegenprüfung → rot; darunter 5 schwarz→rot), 1× „kurz hingestellt“ als
gehfähig, 1× Puls-Befund nicht erkannt (H055-1, rot→gelb, einziger verpasster Roter), Rest Einzelfälle.
Änderung: kern-v3 = kern-v2 ohne Rot-Kurzschluss + `verify_alarm` (auch Alarmwerte per Mikroprompt bestätigen;
unbestätigt → Feld unbekannt → App fragt nach) + präzisere Behauptungstexte (Blutung: „Verletzung/Amputation/Blut an
Kleidung allein reicht nicht“; gehfähig: „Sitzen/kurz Stehen ist kein Gehen“).
Hypothese: Genauigkeit ≥ +2 Pkt. vs. kern-v2, rot verpasst nicht schlechter, Rückfragen +0,1 bis +0,4.
Entscheidung: v3 wird Hauptkandidat, wenn Genauigkeit ≥ v2 und rot verpasst ≤ v2. Achtung: an denselben Dev-Fehlern
entwickelt → Effekt auf hard-dev optimistisch; Bestätigung nur auf hard-test.

### V4 kern-v4 (Runde 2, ~21:33 UTC) – aus Fehleranalyse V3
Befund V3 (s. u.): neuer verpasster Roter H081-2 rot→grün ohne Rückfrage: „sitzt auf dem Bordstein“ wurde als gehfähig
bestätigt; zugleich wurde das AF-Zitat „34“ als „Kurzantwort, nicht gefragt“ verworfen (Code-Fehler: Kurzzitat-Regel
gilt auch für Zahlen). Alle 3 grün-Fehler von v3 sind falsches gehfähig=ja.
Änderungen v4 (= v3 +): (a) Kurzzitat-Regel nicht für atemfrequenz (Zahl wird ohnehin per beleg_zahl_ok geprüft);
(b) Konsistenzregel „gehfähig=ja nur ohne Widerspruch“: Steht im Zustand ein Alarmbefund (AF<10/>30, kein Puls, befolgt
nicht, keine Atmung, kritische Blutung) oder kam gehfähig=ja ungefragt im selben Satz wie ein Alarmbefund, wird
gehfähig=ja NICHT übernommen, sondern ausdrücklich nachgefragt (gefragte Antwort zählt dann).
Hypothese: rot verpasst ≤ 1/78 (wie v2), Genauigkeit ≥ 0,95, Rückfragen ≤ 1,2.
Entscheidung: v4 wird Hauptkandidat, wenn rot verpasst ≤ v2 (1/78) und Genauigkeit ≥ v2 (0,919).

### V2a Modell-Bake-off auf kern-v4 (Runde 3, 01:45 UTC) – F3 (Änderung ggü. V2: Basis-Config jetzt kern-v4 statt kern-v2,
weil V4-Kriterium erfüllt ist; Hypothese/Entscheidungsregel von V2 unverändert)
Configs configs/kern-v4-{g4e2b,g4e4b,q4b,q2b,m3b,phi4m,l3b,g3ne4b}.json (nur `model` getauscht, Simulator bleibt medgemma-e4b,
L4-GPU). Stufe 1: hard-dev --n 20 (Label r3-kern-v4-<k>@hard-dev-n20); Modelle mit ≥ 10 % technischen Fehlern oder
Genauigkeit < 0,6 auf n=20 fallen raus. Stufe 2: volle 172 Fälle. Entscheidung wie V2 (≤ 3 Pkt. vom besten und ≤ gleich
viele verpasste Rote → gleichwertig → kleinstes/schnellstes gewinnt). Top-2–3 + ein Qwen + Ministral gehen ins Finetuning.

### V5 Finetuning (F4) (Runde 3, 02:50 UTC)
Daten: ft/train.jsonl 3310 Züge (224 Gruppen) / ft/val.jsonl 360 (24 Gruppen, eigene te-train-Familien), nur aus
te-train abgeleitet (Opus schreibt Äußerungen, Ziel = kern-Extraktions-JSON). Gleiche Daten/Hyperparameter für alle:
LoRA r=16, α=32, lr 1e-4, 2 Epochen, effektive Batch 32, bester Val-Loss (Early Stop bei +2 %). Modelle:
Gemma-4-E2B, MedGemma-2-E4B, Ministral-3-3B, Qwen3.5-4B (Wunsch Nutzer: mehrere Familien). Merged → HF privat
Acreturs/triage-kern-<run>, Eval über Modal mit configs/kern-v4-ft-<run>.json (nur model getauscht).
Hypothese: LoRA verbessert schwächere Basismodelle (Ministral/Qwen) um ≥ 3 Pkt. Genauigkeit auf hard-dev; bei
Gemma/MedGemma (schon ~0,95–0,97) kein Verlust und ≤ gleich viele verpasste Rote. Achtung Domänenwechsel:
Trainingsfälle stammen aus TriageEdge-Familien, hard-dev ist ein anderer Generator → echter Transfer-Test.
Entscheidung: FT-Modell ersetzt sein Basismodell im Bake-off, wenn rot verpasst ≤ Basis und Genauigkeit ≥ Basis − 1 Pkt.
**Abweichung (Runde 5, 02:40 UTC, vor jeder Auswertung dieser Läufe):** g4e4b, mg4b und q4b nur **1 Epoche** (104 Schritte),
weil die 4B-Modelle auf 24-GB-Karten ~72 s/Schritt brauchen und 2 Epochen das 3-h-Joblimit reißen würden (kein Upload).
g4e2b und m3b: 2 Epochen wie vorregistriert. Gemma-4-E4B (neuer Gewinner aus V2a) zusätzlich aufgenommen.

### V6 Ablationen Gewinner kern-v4 + Gemma-4-E4B (Runde 3, 01:55 UTC) – F1/F2
Referenz r3-kern-v4-g4e4b@hard-dev (0,994, 1/78). Je eine Komponente aus (configs/kern-v4-g4e4b-<k>.json):
ohne-verify (Bestätigung beruhigender Werte), ohne-verifyalarm (Bestätigung Alarmwerte), ohne-zahlfix, ohne-gehkonsistenz,
k1 (keine Sammelfrage), reihenfolge (statt Entscheidungswert), ohne-fragekontext. Hypothesen wie V1 plus: ohne-verifyalarm
→ Übertriage ↑ (erfundene Blutung); ohne-gehkonsistenz → grün-Fehler/rot verpasst ↑; ohne-zahlfix → ≈ (seltener Fall).
Primär rot verpasst, sekundär Genauigkeit/Untertriage/RQ. 7 Tests → Bonferroni 0,05/7 ≈ 0,007. Kriterium wie V1.
Bei einem stärkeren Modell können Komponenten überflüssig werden – das ist eine legitime Antwort (Handy-Latenz).

### V7 Robustheit Gewinner auf anderen Dev-Sets (Runde 4, 02:00 UTC) – F1/F3/F5
Gemma-4-E4B kern-v4 (configs/kern-v4-g4e4b.json) gepaart gegen MedGemma-2-E4B kern-v4 (configs/kern-v4.json) auf
te-dev n=120 (Variante feldkh, gleiche 120 Fälle wie r1-kern-v2@te-dev-n120) und test50de (50, mSTaRT). Labels
r4-kern-v4[-g4e4b]@te-dev-n120 / @test50de. Hypothese: Gemma-4-E4B ist auf beiden Sets nicht schlechter
(rot verpasst ≤ MedGemma, Genauigkeit ≥ MedGemma − 3 Pkt.). Primär rot verpasst, sekundär Genauigkeit/RQ.
Entscheidung: verfehlt Gemma-4-E4B das Kriterium auf einem Set, bleibt MedGemma gleichrangiger Kandidat für die
Endauswertung (beide in Top-3); sonst bleibt Gemma-4-E4B Hauptmodell. 4 Vergleiche, deskriptiv (keine Bonferroni-Entscheidung).

### V8 Quantisierung wie auf dem Handy (Runde 4, 02:05 UTC) – F3/Machbarkeit
Alle bisherigen Zahlen stammen von bf16 auf vLLM; auf dem iPhone läuft int4 (LiteRT .litertlm 3,3–3,7 GB bzw. MLX 4-bit).
Proxy: offizielles QAT-int4 `google/gemma-4-E4B-it-qat-w4a16-ct` (compressed-tensors, vLLM) in kern-v4
(configs/kern-v4-g4e4b-qat.json, nur model getauscht), gepaart gegen r3-kern-v4-g4e4b@hard-dev. Erst --n 20, dann 172.
Hypothese: int4-QAT kostet ≤ 2 Pkt. Genauigkeit und verpasst ≤ 1 Roten mehr. Primär rot verpasst.
Entscheidung: erfüllt → Bericht empfiehlt QAT-int4 ohne Vorbehalt (und Endauswertung nutzt zusätzlich die QAT-Variante
als „Handy-realistische“ Zeile); verfehlt → Quantisierung als Hauptrisiko im Bericht, Empfehlung 8-bit/größeres Budget.
Grenze: QAT-w4a16 auf vLLM ≠ bitgenau LiteRT-Laufzeit (anderer Kernel/Quantisierer) – nur Näherung.

### V9 Gebündelte Verifikation (Runde 4, 02:15 UTC) – Latenz/Handy
kern-v4-g4e4b braucht ~6,2 Modellaufrufe/Fall (kosten.jsonl), davon ~4 Verify-Mikroprompts (ohne-verify: 1,5/Fall).
Änderung: `verify_sammel: true` prüft alle Behauptungen eines Zugs in EINEM Aufruf (Schema c0..cn), sonst identisch
(configs/kern-v4-g4e4b-vs.json). Gepaart gegen r3-kern-v4-g4e4b@hard-dev. Hypothese: Aufrufe/Fall ≤ 4,0, rot verpasst
≤ 1/78, Genauigkeit ≥ 0,994 − 2 Pkt. Primär rot verpasst, sekundär Aufrufe/Fall und Genauigkeit.
Entscheidung: erfüllt → verify_sammel wird Teil der empfohlenen Konfiguration (kern-v5); sonst bleibt Einzelprüfung.
Erst --n 20 (Abbruch bei technischen Fehlern), dann 172.

### V10 ASR-Robustheit (Runde 4, 02:20 UTC) – F6 (Audio-Nähe) / F5
asr.py: Opus schreibt Erstsatz + Antworten jedes hard-Falls als On-Device-ASR-Transkript um (Kleinschreibung, fehlende
Satzzeichen, Füllwörter, Homophone in nicht-befundtragenden Wörtern, Zahlwörter/getrennte Zahlen), bedeutungserhaltend
(Negationen + Zahlwerte bleiben). Labels/Felder unverändert. hard-dev-asr (Dev) jetzt; hard-test-asr wird erzeugt, aber
erst in der Endauswertung ausgewertet (kein Blick auf Ergebnisse vorher). Vergleich: kern-v4-g4e4b (+ vs, falls V9
erfüllt) und B0 MedGemma direct dialog auf hard-dev-asr, gepaart gegen dieselben Konfigs auf hard-dev (gleiche IDs).
Hypothese: kern verliert ≤ 3 Pkt. Genauigkeit und verpasst ≤ 1 Roten mehr (Feldextraktion mit Zitat ist robust gegen
Formfehler); B0 verliert mehr. Primär rot verpasst. Entscheidung: verfehlt → ASR-Robustheit als Grenze/Empfehlung
(z. B. Vorschalt-Normalisierung) im Bericht, ggf. Normalisierer-Experiment. Grenze: von Opus simulierte ASR ≠ echtes Audio.

### V11 Strenger Puls (Runde 4, 02:30 UTC) – aus Fehleranalyse (einziger verpasster Roter H055-1)
Befund: Gemma-4-E4B extrahiert aus „ضغطت على يدي“ (hat meine Hand gedrückt) radialispuls=ja, Verify bestätigt
(Behauptung „a radial/wrist pulse is palpable“ zu knapp) → Puls nie gefragt → gelb statt rot. Reproduziert (deterministisch).
Änderung `puls_streng: true` (configs/kern-v4-g4e4b-puls.json): Extraktions-Prompt + Verify-Behauptung nennen die
Verwechslung ausdrücklich (nur tatsächlich getasteter Puls; Händedruck = befolgt). Analog zu gehfähig/Blutung.
Hypothese: rot verpasst 0/78 auf hard-dev, Genauigkeit ≥ 0,994 − 1 Pkt., RQ ≤ +0,1. Entscheidung: erfüllt → Teil von
kern-v5. Vorbehalt: an hard-dev-Fehler entwickelt → hard-dev-Zahl optimistisch; zusätzlich Kontrolle auf te-dev n120
(keine Verschlechterung) und hard-dev-asr; Bestätigung nur auf hard-test.

## Befunde
### V5c FT Gemma-4-E4B + MedGemma-2-E4B (Runde 8, 04:36 UTC) – Ersetzungsregel ERFÜLLT (alle drei), Effekte n.s.
hard-dev (172/78 rot): **FT-mg4b (kern-v4)** 0,994 vs. Basis r2-kern-v4 0,971 (Δ +2,3 [+0,6; +4,7], McNemar 0:4 p=0,125),
rot verpasst 1/78 = Basis. **FT-g4e4b (kern-v4)** 0,994 = r3-kern-v4-g4e4b 0,994 (identisch, 0:0), 1/78.
**FT-g4e4b (kern-v5)** 1,000 vs. kern-v5 0,994 (0:1, p=1), 0/78.
hard2-dev (120/59 rot) vs. r5-kern-v5 0,992: FT-g4e4b-v5 1,000 (0:1), FT-g4e4b-v4 1,000 (0:1), FT-mg4b 0,992 (1:1);
alle 0/59 rot verpasst; RQ leicht höher (1,19–1,23 vs. 1,16).
Bewertung: V5-Ersetzungsregel für alle erfüllt; Hypothese „kein Verlust“ erfüllt; kein signifikanter Gewinn (Decke).
Bei MedGemma (schwächere Basis) der größte, aber nicht signifikante Zugewinn – konsistent mit F4 „FT hilft schwächeren
Modellen etwas, Architektur macht den Hauptteil“.
**K3-Entscheidung (VE-Regel erfüllt, Tie-Break hier festgelegt vor jedem Testlauf):** Mehrere FT-Modelle erfüllen die
Regel; VE nennt keinen Tie-Break. Gewählt: **kern-v5-ft-g4e4b** als zusätzlicher Kandidat (end_kandidaten_extra.txt),
weil er exakt gepaart zu K1 ist (nur Gewichte getauscht) und F4 auf dem Testset direkt beantwortet. kern-v4 (MedGemma)
bleibt trotzdem im Lauf, damit der vorregistrierte Architekturvergleich K3 vs. B0 erhalten bleibt. FT-mg4b wird nicht
auf Test evaluiert (sonst Mehrfachvergleiche ohne Vorregistrierung). Alles sekundär/explorativ; der Primärtest (K1 vs.
7 Baselines) ist davon unberührt. Handy-Hinweis: FT-g4e4b bräuchte eine eigene LiteRT-Konvertierung (nicht getestet).
### V15b Handy-Artefakt auf hard2-dev (Runde 8, 04:30 UTC) – Kriterium ERFÜLLT
r7-handy-litert-kern-v5@hard2-dev-n20 (LiteRT-LM, gemma-4-E4B-it.litertlm int4, Server-CPU): 0 technische Fehler,
**20/20 gleiche Kategorie** wie r5-kern-v5@hard2-dev (Modal bf16), 20/20 korrekt, **0/14 rot verpasst**, RQ 1,10 vs. 1,05
(ein Fall eine Rückfrage mehr). Latenz Median 44,8 s/Fall-Zug (CPU-Obergrenze, nicht Handy). → Handy-Befund gilt auch
mehrsprachig (n=20, de/pl/it). Grenze: nur 20 Fälle, 3 Sprachen, keine nicht-lateinische Schrift in dieser Stichprobe.
### V17 Gebündelte Verifikation auf kern-v5 (Runde 7, 04:06 UTC) – Kriterium ERFÜLLT → explorativ in Endauswertung
| Lauf | hard-dev Acc / rot / Aufrufe pro Fall / RQ | hard2-dev Acc / rot / Aufrufe pro Fall / RQ |
|---|---|---|
| kern-v5 (r4-kern-v4-g4e4b-puls, r5-kern-v5) | 0,994 / 0/78 / 6,24 / 1,10 | 0,992 / 0/59 / 6,16 / 1,16 |
| **kern-v5-vs** (r7-kern-v5-vs) | 0,983 [0,960–1,0] / **0/78** / **4,12** / 1,09 | 0,983 [0,958–1,0] / **0/59** / **4,28** / 1,16 |
Δ Genauigkeit −1,2 Pkt. (2:0, p=0,5) bzw. −0,8 (1:0, p=1), beide Fehler Übertriage → Kriterium (0 verpasste Rote,
≥ −2 Pkt., ≤ 4,3 Aufrufe/Fall) erfüllt. −34 % / −31 % Modellaufrufe. Aufrufe gezählt aus kosten.jsonl (ohne /sim).
**VE-Nachtrag (04:07 UTC, vor jedem Testlauf):** kern-v5-vs explorativ auf hard-test + hard2-test (endauswertung.sh),
nicht Teil der Primärfamilie; Vergleich nur gegen K1 (Äquivalenzspanne ±3 Pkt., rot verpasst).
### V15 Handy-Artefakt LiteRT-LM (Runde 7, 03:55 UTC) – Kriterium ERFÜLLT
r6-handy-litert-kern-v5@hard-dev-n20 (offizielles gemma-4-E4B-it.litertlm, 3,66 GB, LiteRT-LM-Python auf Server-CPU,
JSON-Constrained-Decoding, kern-v5 unverändert): **20/20 richtig, 0/8 rot verpasst, 0 technische Fehler**, RQ 1,10,
identisch zu Modal-kern-v5 bf16 (r4-kern-v4-g4e4b-puls, 20/20, RQ 1,05) und QAT-int4 (r4-kern-v5-qat, 20/20) auf
denselben 20 Fällen (McNemar 0:0). Latenz CPU (Obergrenze, Handy-GPU/NPU schneller): 124 Aufrufe = 6,2/Fall;
Extraktion Median 33,8 s (43×), Verify Median 9,2 s (81×); Laufzeit 2110 s / 20 Fälle ≈ 105 s/Fall (Simulator sim_hard ist deterministisch, kein LLM → reine Pipeline-Zeit, komplett offline ohne Modal).
→ „Handy-Format funktioniert mit dieser Pipeline“ (n=20, kleine Stichprobe; keine Aussage über seltene Abweichungen).
Latenz ist der Engpass → gebündelte Verifikation (V9, −34 % Aufrufe) für die App empfehlen.
### V16 Ablationen + Baselines auf hard2-dev (Runde 7, 03:45 UTC) – (a) TEILWEISE, (b) ERFÜLLT (Genauigkeit), (c) ≈, (d) ERFÜLLT
Gepaart auf 120 Fällen / 40 Familien (59 rot), Referenz r5-kern-v5@hard2-dev (0,992 [0,974–1,0], 0/59, RQ 1,16):
| Lauf (r7-…@hard2-dev) | Genauigkeit [KI] | rot verpasst | Untertr. | Übertr. | RQ | McNemar korrekt (Ref:neu) |
|---|---|---|---|---|---|---|
| kern-v5-ohne-verify | 0,933 [0,884–0,975] | 0/59 | 2,5 % | 4,2 % | 1,03 | 7:0, p=0,016 (Bonferroni 0,0125 knapp verfehlt) |
| kern-v5-ohne-verifyalarm | 0,958 [0,915–0,992] | 0/59 | 0 % | 4,2 % | 1,08 | 4:0, p=0,125 |
| kern-v5-reihenfolge | 1,000 | 0/59 | 0 % | 0 % | 1,17 | 0:1, p=1 |
| kern-v5-kurz (Referenz Kurzantworten) | 1,000 | 0/59 | 0 % | 0 % | 1,17 | – |
| kern-v5-kurz-ohne-fragekontext | 0,675 [0,578–0,759] | 3/59 | 4,2 % | 28,3 % | 1,63 (41 % offen) | 39:0, **p=4e-12**; rot 3:0 p=0,25 |
(a) Richtung wie auf hard-dev (−5,8 / −3,3 Pkt.; ohne verify: Untertriage 2,5 %, beide: Übertriage 4,2 %), aber nur
ohne-verify ≥ 3 Pkt. und p knapp über der Bonferroni-Schwelle → „gerichtet repliziert, nicht signifikant“. Zusammen mit
V6 (p=0,00024 / 0,0039) bleibt die Verifikation. (b) Fragekontext bei Kurzantworten: −32,5 Pkt. (Bonferroni-signifikant),
+3 verpasste Rote (Kriterium ≥ 2 erfüllt, Einzel-p=0,25) → repliziert V14 auf unabhängigem Set. (c) Reihenfolge ≈
(+1 Fall, RQ +0,01) → Fragepolitik nach Entscheidungswert bringt auf hard2 nichts Messbares; Sammelfrage ist der RQ-Hebel.
(d) Baselines hard2-dev (kern-v5 vs. …, McNemar korrekt / rot):
| Baseline | Genauigkeit | rot verpasst | Übertr. | RQ | korrekt | rot |
|---|---|---|---|---|---|---|
| B0 dialog (r5-b0-direct-dialog) | 0,400 | 34/59 | 24 % | 0 | 71:0 p=8e-22 | 34:0 p=1e-10 |
| B0 ganz | 0,767 | 15/59 | 6,7 % | 0 | 28:1 p=1e-7 | 15:0 p=6e-5 |
| B1 base-fallwahl | 0,625 | 7/59 | 30 % | 3,91 (59 % offen) | 44:0 p=1e-13 | 7:0 p=0,016 |
| B2 Team-Instruktion | 0,483 | 23/59 | 22,5 % | 0,38 | 62:1 p=1e-17 | 23:0 p=2e-7 |
| B3 Regex | 0,500 | 2/59 | 48 % | 5,79 (96 % offen) | 59:0 p=3e-18 | 2:0 p=0,5 |
| B4 Qwen3-32B dialog | 0,458 | 33/59 | 25 % | 0 | 64:0 p=1e-19 | 33:0 p=2e-10 |
| B4 Qwen3-32B ganz | 0,675 | 13/59 | 22 % | 0 | 38:0 p=7e-12 | 13:0 p=2e-4 |
→ Bild wie hard-dev; Generalisierung der Überlegenheit auf ein nicht zur Entwicklung genutztes Set (explorativ). B3
verpasst kaum Rote nur, weil fast alles offen bleibt (= rot gewertet) – Übertriage 48 %.
### Fehleranalyse MedGemma J075-2 (Runde 7, 03:36 UTC) – F3/F5
r5-kern-v4@hard2-dev, pl, rot→grün ohne Rückfrage: erster Satz handelt von einer ANDEREN Patientin („ściska mi rękę …
wykonuje polecenia“) und dem eigentlichen Patienten („jeszcze go nie sprawdzałem bo wymiotuje“ = noch nicht geprüft,
erbricht). MedGemma extrahiert gehfähig=ja ohne Beleg für den Patienten, und die Verifikation bestätigt es → grün, Fall
fertig. Gemma-4-E4B (kern-v5) fragt nach und trifft rot. Fehlertyp: Patientenzuordnung bei zwei Personen im Satz +
Verify-Mikroprompt prüft nur „wird das gesagt“, nicht „über DIESEN Patienten“. Mögliche Abhilfe (nicht umgesetzt,
Testdaten-Regel/Kandidaten fix): gehfähig=ja nur aus gefragter Antwort übernehmen. Im Bericht als Grenze nennen.
### V5 FT Qwen3.5-4B (Runde 6, 03:30 UTC) – Ersetzungsregel ERFÜLLT, Hypothese „≥ 3 Pkt.“ NICHT erfüllt; kein K3
r6-kern-v4-ft-q4b@hard-dev (1 Epoche, Acreturs/triage-kern-q4b): 0,977 [0,952–0,994], rot verpasst 1/78 (= Basis),
Übertriage 1,7 % (Basis 3,5 %), RQ 1,15 vs. Basis r3-kern-v4-q4b 0,959: Δ +0,017 [0; 0,041], McNemar 4:1 p=0,375.
→ ersetzt seine Basis (rot ≤, Acc ≥ −1 Pkt.), aber +1,7 statt ≥ 3 Pkt. und n.s.; bleibt unter Gemma-4-E4B (0,994).
hard2-dev: 0,983, 0/59 vs. kern-v5 0,992 (1:2, p=1) → VE-Bedingung „hard2-dev ≥ kern-v5“ verfehlt → **K3 bleibt
kern-v4 (MedGemma)**. Bilanz F4 bisher: LoRA (Transfer TriageEdge→hard) bringt kleine, nicht signifikante Effekte
(g4e2b −1,2 Pkt. / 0 statt 2 verpasste Rote; q4b +1,7 Pkt.). Gemma-4-E4B-/MedGemma-FT (34504/34505) folgen ≈ 05:00.
### B1 bei knappen Antworten (Nachtrag V14, 03:30 UTC)
r6-base-fallwahl-kurz@hard-dev: 0,494 [0,423–0,563], rot verpasst 5/78, 80 % offen, RQ 4,87 (Normalsimulator: 0,610,
63 % offen) → die aktuelle App-Logik verschlechtert sich bei realistischen Kurzantworten weiter; kern-v5-kurz 86:0
(p=3e-26), rot 5:0 (p=0,0625).
### V14 Knappe Antworten (Runde 6, 03:22 UTC) – (a) ERFÜLLT, (b) BESTÄTIGT: Fragekontext ist bei Kurzantworten essenziell
hard-dev 172, Simulator antwortet nur „ja/nein/Zahl“ (Sammelfrage: „nein, ja, 14“), gepaart gegen r6-kern-v5-kurz:
| Lauf | Genauigkeit [KI] | rot verpasst | Untertr. | Übertr. | RQ | offen | McNemar korrekt / rot |
|---|---|---|---|---|---|---|---|
| **kern-v5, kurz** (r6-kern-v5-kurz) | **0,994** [0,982–1,0] | **0/78** | 0 % | 0,6 % | 1,09 | 0,6 % | – |
| ohne Fragekontext, kurz | 0,721 [0,659–0,783] | **9/78** (11,5 %) | 5,8 % | 22,1 % | 1,37 | 22 % | 0:47, p=1e-14 / 0:9, **p=0,0039** |
| k1 (keine Sammelfrage), kurz | 1,000 | 0/78 | 0 % | 0 % | 1,89 | 0 % | 1:0, p=1 |
| Referenz Normalsimulator (r4-kern-v4-g4e4b-puls) | 0,994 | 0/78 | 0 % | 0,6 % | 1,11 | 1,2 % | 0:0 |
(a) kern-v5 ist gegen knappe Antworten robust (identisch zur Satzantwort-Bedingung). (b) **Ohne Fragekontext bricht
die Pipeline ein** (−27 Pkt., +9 verpasste Rote, beide Bonferroni-signifikant < 0,017) → Befund V1/V6 „Fragekontext ohne
Effekt“ war ein Artefakt des zu redseligen Simulators; korrigiert. Das ist auch der Mechanismus hinter Fable-Befund 1
(B1 gibt die Frage nicht ans Modell). (c) Sammelfrage k=3 kostet bei Kurzantworten nichts Messbares (k1: +1 Fall, n.s.)
und spart 0,8 Rückfragen/Fall → bleibt. B1 base-fallwahl-kurz läuft noch (Nachtrag).
### V13/V13b Lazy Verify (Runde 6, 03:25 UTC) – beide Kriterien NICHT erfüllt (Sicherheit ok, Ersparnis zu klein)
| Lauf | hard-dev Acc / rot verpasst / Aufrufe pro Fall | hard2-dev Acc / rot verpasst / Aufrufe pro Fall |
|---|---|---|
| kern-v5 Referenz (r4-kern-v4-g4e4b-puls, r5-kern-v5) | 0,994 / 0/78 / 6,24 | 0,992 / 0/59 / 6,16 |
| V13 lazy (r6-kern-v5-lazy) | 0,994 (McNemar 0:0) / 0/78 / **5,82** | 1,000 (0:1, p=1) / 0/59 / **5,76** |
| V13b lazy+gebündelt (r6-kern-v5-lazys) | 0,983 (2:0, p=0,5) / 0/78 / **4,09** | 0,983 (1:0, p=1) / 0/59 / **4,28** |
Ziel war ≤ 4,5 (V13) bzw. ≤ 3,5 (V13b) → beide verfehlt, kein K4. Grund: gelbe Fälle brauchen alle 5 beruhigenden Werte
bestätigt; „Entscheidungsrelevanz“ spart nur bei früh entschiedenen roten/schwarzen Fällen (−7 %). Bündelung bringt
fast alles (V9 allein: 4,11) – Lazy oben drauf nichts Messbares. Rückfragen unverändert (1,09–1,17). Für den Bericht:
Latenzhebel ist die Bündelung (≈ −34 % Aufrufe, gleiche Sicherheit auf 2 Dev-Sets), nicht vorregistriert bestätigt.
### V12 Hard-Bench 2 (Runde 5, 03:00 UTC) – Kriterium ERFÜLLT → Generalisierung auf neue Sprachen/Muster
Datensatz: hard2-dev 120 Fälle / 40 Familien (rot 59, gelb 25, schwarz 19, grün 17; de 33, it 25, pl 22, fr/fa/ru 11, pt 7),
hard2-test 191 / 60 (TABU). sha256 in bench/sha256.txt. 89 von 400 geplanten Fällen verworfen (Gehfähig-Plausibilität bei
schwellennaher AF, 9 Opus-Gegenprüfungs-Abweichungen v. a. „befolgt“, 3 Kategoriewörter) → grün unterrepräsentiert (14 %).
- r5-kern-v5@hard2-dev: **0,992 [0,974–1,0], rot verpasst 0/59**, Übertriage 0,8 %, RQ 1,16, offen 0,8 %; Familien alle
  richtig 0,975 [0,925–1,0]. Einziger Fehler J040-1 (gelb, offen geblieben). Alle Sprachen 100 % außer de 32/33.
- r5-kern-v5-qat@hard2-dev (int4): 0,983, 0/59 (vs. kern-v5 2:1, p=1).
- r5-kern-v4@hard2-dev (MedGemma-2-E4B): 0,983, **1/59 rot verpasst (J075-2 pl: rot→grün)**, vs. kern-v5 McNemar 2:1 p=1.
- r5-b0-direct-dialog@hard2-dev (B0): 0,400 [0,318–0,484], **34/59 rot verpasst (58 %)**, Untertriage 36 %;
  kern-v5 vs. B0: Δ +0,592 [0,504–0,678], McNemar 71:0 p=8e-22; rot 34:0 p=1e-10. Familien alle richtig B0 0,10.
→ Die Architektur (Extraktion + Verify + Code-Entscheidung + Fragepolitik) überträgt sich ohne Änderung auf 6 neue
Sprachen, neue Verletzungsmuster und schwellennahe AF. Vorbehalt: auch hard2 ist für kern-v5 nahe der Decke; derselbe
Generator-Typ (Opus) → Generatorbias nicht ausgeschlossen. hard2-test wird zusätzliches Endauswertungs-Set.
### B4 Qwen3-32B (Runde 5, 02:58 UTC) – jetzt lauffähig (A100-80GB erzwungen)
r5-b4-q32b-direct-dialog@hard-dev 0,465 [0,390–0,547], 32/78 rot verpasst; r5-b4-q32b-direct-ganz@hard-dev 0,669
[0,599–0,738], 14/78 → großes Modell ohne Architektur weit unter kern-v5 (0,994, 0/78) und unter B0-ganz (0,773).
Ersetzt Qwen3-14B als B4 in der Endauswertung (14B läuft zusätzlich mit).
### V5 FT Gemma-4-E2B (Runde 5, 03:00 UTC) – Kriterium knapp NICHT erfüllt (Genauigkeit), rot-Kriterium erfüllt
r5-kern-v4-ft-g4e2b@hard-dev 0,948 [0,915–0,977], 0/78 rot verpasst (Basis r3-kern-v4-g4e2b 0,959, 2/78), Übertriage
5,2 %, offen 5,8 %; Δ −0,012 [−0,048; 0,023], McNemar 7:5 p=0,77. FT Ministral-3-3B: gemergtes bf16-Repo wird von Modal
nicht geladen (30 min ohne Antwort; Basis ist FP8 + Mistral-params.json) → nicht evaluierbar, abgebrochen.
### V11-Kontrollen + Kandidaten (Runde 5, 02:35 UTC) – kern-v5 bestätigt
- te-dev n120: r4-kern-v5@te-dev-n120 1,000 / 0/46 rot verpasst = kern-v4-g4e4b (McNemar 0:0) → keine Verschlechterung.
- hard-dev-asr: r4-kern-v5@hard-dev-asr 0,983 [0,960–1,0], 0/78 vs. kern-v4-g4e4b 0,988 (Δ −0,006 [−0,029; 0,012],
  McNemar 2:1, p=1), Übertriage 1,7 %, offen 3,5 % → keine signifikante Verschlechterung, Kriterium erfüllt.
- QAT-int4 mit kern-v5 (r4-kern-v5-qat@hard-dev): 0,988 [0,970–1,0], 0/78, Δ −0,006 vs. kern-v5 (2:1, p=1) → int4 ok.
- MedGemma mit kern-v5 (r4-kern-v5-mg@hard-dev): 0,953 [0,921–0,982], 1/78 rot verpasst, Untertriage 1,7 %;
  vs. kern-v5 Gemma-4-E4B Δ −0,041 [−0,074; −0,012], McNemar 8:1 p=0,039 (explorativ) → Gemma-4-E4B bleibt Hauptmodell.
### V11 Strenger Puls (Runde 4, 02:20 UTC) – Kriterium ERFÜLLT → kern-v5
r4-kern-v4-g4e4b-puls@hard-dev: Genauigkeit 0,994 [0,982–1,0] (Δ 0, McNemar 1:1), **rot verpasst 0/78** (vorher 1/78;
H055-1 jetzt rot), Untertriage 0 %, Übertriage 0,6 %, RQ 1,11 (+0,01), offen 1,2 %, Familien alle richtig 0,96,
Familien mit verpasstem Rot 0; Aufrufe/Fall 6,24 (=). → **kern-v5 = configs/kern-v5.json** (Gemma-4-E4B, kern-v4 +
puls_streng). Vorbehalt bleibt: an hard-dev-Fehler entwickelt; Kontrollen te-dev n120 + hard-dev-asr laufen (Labels r4-kern-v5@…).
### V10 ASR-Robustheit (Runde 4, 02:20 UTC) – Kriterium ERFÜLLT
hard-dev-asr (172, asr.py; Zahlwert-Check: 12 Ziffer↔Zahlwort-Wechsel, alle wertgleich). kern-v4-g4e4b: Genauigkeit 0,988
[0,971–1,0] vs. 0,994 auf hard-dev (Δ −0,006 [−0,024; 0,012], McNemar 2:1, p=1), rot verpasst 0/78 (hard-dev 1/78),
Übertriage 1,2 %, offen 2,3 %, RQ 1,13, Familien alle richtig 0,92. B0 (MedGemma direct dialog): 0,448 vs. 0,407
(n.s., p=0,23), rot verpasst 36 % vs. 40 %. → Die zitatbasierte Extraktion verliert durch ASR-Formfehler nichts
Messbares; kein Normalisierer nötig (V11-Normalisierer entfällt). Grenze: Opus-simulierte, bedeutungserhaltende ASR –
echte Fehlerkennungen von Befundwörtern/Zahlen sind nicht abgedeckt.
### V8 Quantisierung QAT-int4 (Runde 4, 02:15 UTC) – Kriterium ERFÜLLT
r4-kern-v4-g4e4b-qat@hard-dev (`google/gemma-4-E4B-it-qat-w4a16-ct`, L4): Genauigkeit 0,988 [0,970–1,0] (Δ −0,006
[−0,018; 0], McNemar 1:0, p=1), rot verpasst 1/78 (=), Untertriage 0,6 %, Übertriage 0,6 % (H090-1 gelb→rot), RQ 1,11,
offen 0,6 %, Familien alle richtig 0,94; 6,5 Aufrufe/Fall. Hypothese (≤ 2 Pkt., ≤ +1 verpasster Roter) bestätigt →
int4-QAT ohne messbaren Sicherheitsverlust; empfohlen als Handy-Format (.litertlm 3,3–3,7 GB). Endauswertung bekommt
eine zusätzliche Zeile „kern-v4-g4e4b-qat“. Grenze: vLLM-w4a16 ≠ LiteRT-Laufzeit bitgenau.
### V9 Gebündelte Verifikation (Runde 4, 02:15 UTC) – Kriterium knapp NICHT erfüllt
r4-kern-v4-g4e4b-vs@hard-dev: Genauigkeit 0,988 [0,971–1,0] (Δ −0,006 [−0,018; 0], McNemar 1:0, p=1; einziger Unterschied
H035-0 gelb→rot = Übertriage), rot verpasst 1/78 (=), Untertriage 0,6 % (=), RQ 1,08, Familien alle richtig 0,94.
Modellaufrufe 707/172 = **4,11/Fall** (Referenz 1070/172 = 6,22; −34 %). Vorregistriert war ≤ 4,0 → Kriterium verfehlt
(knapp); Sicherheitsteil (rot verpasst, Genauigkeit ≥ −2 Pkt.) erfüllt. Nach Regel wird verify_sammel NICHT Standard
in kern-v5; im Bericht als nachträglich benannte Latenz-Option (−2 Aufrufe/Fall bei gleicher Sicherheit auf hard-dev)
geführt, ausdrücklich als nicht vorregistriert bestätigt.
### V7 Robustheit (Runde 4, 02:10 UTC) – Kriterium erfüllt, aber Sets gesättigt
te-dev n120 (feldkh): MedGemma kern-v4 1,000 / Gemma-4-E4B kern-v4 1,000, beide 0 rot verpasst, RQ 1,82 / 1,81
(r4-kern-v4[-g4e4b]@te-dev-n120). test50de: beide 1,000, 0 verpasst, RQ 1,76 / 1,78, g4e4b 1 Fall offen (vorläufig
richtig). → Gemma-4-E4B bleibt Hauptmodell. Beide Sets trennen die Kandidaten nicht (Deckeneffekt) – Unterscheidung nur
auf hard-dev/hard-test möglich; im Bericht als Grenze von TriageEdge/test50de nennen.
### V6 Ablationen Gemma-4-E4B + kern-v4 (Runde 4, 02:05 UTC) – Referenz r3-kern-v4-g4e4b@hard-dev (0,994, 1/78, RQ 1,09)
| Ablation (r3-kern-v4-g4e4b-…@hard-dev) | Genauigkeit [KI] | Δ Acc [KI] | McNemar p | rot verpasst | Übertr. | RQ |
|---|---|---|---|---|---|---|
| ohne-verify | 0,919 [0,877–0,955] | −0,076 [−0,116; −0,040] | **0,00024** | 2/78 | 5,8 % | 0,96 |
| ohne-verifyalarm | 0,942 [0,904–0,972] | −0,052 [−0,090; −0,022] | **0,0039** | 1/78 | 5,2 % | 0,98 |
| ohne-zahlfix | 0,994 | 0,000 | 1 | 1/78 | 0 % | 1,19 |
| ohne-gehkonsistenz | 0,988 | −0,006 | 1 | 1/78 | 0,6 % | 1,10 |
| k1 (keine Sammelfrage) | 0,983 | −0,012 | 0,5 | 2/78 | 0,6 % | 1,94 |
| reihenfolge | 0,988 | −0,006 | 1 | 1/78 | 0,6 % | 1,11 |
| ohne-fragekontext | 0,983 | −0,012 | 0,5 | 1/78 | 1,2 % | 1,11 |
Schluss (Bonferroni 0,007): **Beide Verifikationsstufen bleiben** (einzige signifikante Komponenten; ohne verify_alarm
erfindet das Modell Alarmwerte → Übertriage 5,2 %; ohne verify zusätzlich Untertriage 2,3 %). Damit gilt H „stärkeres
Modell macht Verify überflüssig“ NICHT – die Absicherung bleibt auch bei Gemma-4-E4B nötig. Übrige Komponenten n.s.,
alle Punktschätzer ≤ Referenz; sie kosten keine Modellaufrufe (reiner Code) → bleiben. Sammelfrage halbiert die
Rückfragen (1,94 → 1,09), Zahl-Fix spart 0,09 Rückfragen. Latenzhebel ist also nur Verify (≈ 4 von 6,2 Aufrufen/Fall)
→ V9 (gebündelte Verifikation).
### V2a Modell-Bake-off auf kern-v4 (Runde 3, 01:50 UTC) – Gemma-4-E4B gewinnt
Stufe 1 (hard-dev n=20, Labels r3-kern-v4-<k>@hard-dev-n20; Referenz MedGemma-E4B auf denselben 20: 0,95):
Gemma-4-E4B 1,00 · Qwen3.5-4B 1,00 · Qwen3-14B 1,00 · Gemma-4-E2B 0,95 · Ministral-3-3B 0,90 · Phi-4-mini 0,70 ·
Qwen3.5-2B 0,50 (raus) · Llama-3.2-3B 0,40 (raus) · Gemma-3n-E4B: kein einziger Aufruf erfolgreich in ~20 min (Modal-
Timeout wie Runde 2) → abgebrochen, raus. Stufe 2 (172 Fälle, gepaart gegen r2-kern-v4@hard-dev = MedGemma-2-E4B):
| Modell in kern-v4 (Label r3-kern-v4-<k>@hard-dev) | Genauigkeit [KI] | rot verpasst | Untertr. | Übertr. | RQ | offen | Δ Acc vs. MedGemma [KI], McNemar |
|---|---|---|---|---|---|---|---|
| MedGemma-2-E4B (r2-kern-v4) | 0,971 [0,943–0,994] | 1/78 | 1,7 % | 1,2 % | 1,02 | 0 % | – |
| **Gemma-4-E4B** (g4e4b) | **0,994** [0,982–1,0] | 1/78 | 0,6 % | 0 % | 1,09 | 0,6 % | +0,023 [0,006; 0,047], 4:0, p=0,125 |
| Qwen3.5-4B (q4b) | 0,959 [0,923–0,988] | 1/78 | 0,6 % | 3,5 % | 1,15 | 1,2 % | −0,012, p=0,75 |
| Gemma-4-E2B (g4e2b) | 0,959 [0,928–0,983] | 2/78 | 1,2 % | 2,9 % | 1,12 | 1,7 % | −0,012, p=0,73 |
| Ministral-3-3B (m3b) | 0,913 [0,874–0,949] | 1/78 | 0,6 % | 8,1 % | 1,34 | 11 % | −0,058 [−0,102; −0,017], p=0,021 |
| Phi-4-mini (phi4m) | 0,733 [0,658–0,799] | 7/78 | 6,4 % | 20,3 % | 1,45 | 17 % | −0,238, p=6e-11 |
| Qwen3-14B (q14b, nicht handytauglich, Obergrenze) | 0,994 [0,982–1,0] | 0/78 | 0 % | 0,6 % | 1,12 | 0,6 % | +0,023, p=0,22 |
Entscheidung nach V2-Regel (≤ 3 Pkt. vom besten 0,994 und ≤ gleich viele verpasste Rote): gleichwertig sind Gemma-4-E4B
und MedGemma-2-E4B (beide 1/78; −2,3 Pkt.); Qwen3.5-4B (−3,5 Pkt.) und Gemma-4-E2B (−3,5, 2/78) knapp außerhalb.
Gleich groß → **Gemma-4-E4B wird Hauptmodell** (bester Punktschätzer, keine Übertriage). Explorativ, n.s. gegen MedGemma.
Handy: Gemma-4-E4B offiziell als .litertlm (litert-community) – Export noch zu prüfen.
**B4 (großes Modell ohne Architektur):** Qwen3-14B `direct` Dialogmodus 0,483 [0,411–0,549], 27/78 Rote verpasst
(r3-b4-q14b-direct-dialog@hard-dev); mit ganzem Text 0,593 [0,516–0,663], 20/78 verpasst (r3-b4-q14b-direct-ganz) –
signifikant SCHLECHTER als B0 MedGemma-E4B direct ganz (0,773; Δ −0,18, p=3e-5): Qwen3-14B weicht vom mSTaRT-Protokoll
ab (14× rot→schwarz, 28× gelb→rot, 17× grün→gelb; 0 technische Fehler). Kernaussage F1/F3: **Architektur schlägt
Modellgröße** – 4B im kern (0,994) vs. 14B direct (0,593). Medgemma-2-26B-A4B/Qwen3-32B/Gemma-4-31B/26B-A4B liefern auf
Modal weiter sofort HTTP 500 (01:40 UTC) → Qwen3-14B ist B4-Ersatz (≤ 40 B, Regel 1 ok).
### V4 kern-v4 (Label r2-kern-v4@hard-dev) – Kriterium ERFÜLLT → Hauptkandidat
Genauigkeit 0,971 [0,943–0,994] (v2: 0,919), rot verpasst 1/78 (= v2), Untertriage 1,7 %, Übertriage 1,2 % (v2: 7,0 %),
Rückfragen 1,02 (v2: 0,86), offen 0 %. Vorregistriertes Kriterium (rot verpasst ≤ 1/78 und Genauigkeit ≥ 0,919) erfüllt;
die zusätzliche Hypothese „Genauigkeit ≥ 0,95, RQ ≤ 1,2“ ebenfalls. Vorbehalt: v3/v4 wurden an hard-dev-Fehlern entwickelt
→ optimistisch; Bestätigung nur auf hard-test. (Ausgewertet Runde 3, 01:40 UTC, aus ergebnisse/letzter_vergleich.json.)
### V3 kern-v3 (Label r2-kern-v3@hard-dev) – Kriterium NICHT erfüllt
Genauigkeit 0,965 [0,936–0,988] (Δ +0,047 [0; 0,094] vs. v2, McNemar 11:3, p=0,057), Übertriage 1,2 % (v2: 7,0 %),
aber rot verpasst 2/78 (v2: 1/78; H081-2 rot→grün neu), Untertriage 2,3 %, Rückfragen 1,08.
Vorregistriertes Kriterium („rot verpasst ≤ v2“) verfehlt → v3 wird nicht Hauptkandidat. verify_alarm wirkt wie erwartet
(erfundene Blutung weg: schwarz→rot von 5 auf 1), die Untertriage-Lücke kommt aus dem Wegfall des Rot-Kurzschlusses +
falschem gehfähig=ja.
### V1 Ablationen (Runde 2) – gepaart gegen r1-kern-v2@hard-dev (Acc 0,919, rot verpasst 1/78, RQ 0,86)
| Ablation (Label r2-kern-v2-…@hard-dev) | Genauigkeit [KI] | Δ Acc [KI] | McNemar p | rot verpasst | RQ |
|---|---|---|---|---|---|
| ohne-verify | 0,855 [0,797–0,907] | −0,064 [−0,110; −0,023] | **0,0034** | 6/78 (Δ +5, p=0,063) | 0,77 |
| ohne-rotkurz | 0,930 [0,895–0,965] | +0,012 [0; 0,029] | 0,5 | 1/78 | 0,95 |
| reihenfolge | 0,895 [0,847–0,940] | −0,023 [−0,048; −0,006] | 0,125 | 1/78 | 0,89 |
| k1 (keine Sammelfrage) | 0,913 [0,866–0,955] | −0,006 | 1 | 1/78 | 1,52 |
| ohne-fragekontext | 0,919 | 0,000 | 1 | 1/78 | 0,87 |
Schluss (vorregistriertes Kriterium): **Verify bleibt** (einzige Bonferroni-signifikante Komponente; schützt vor
Untertriage: +6,4 Pkt. ohne). **Rot-Kurzschluss fliegt** (Entfernen verschlechtert nichts, +2 Fälle richtig, kein
Roter verpasst). **Wert-Politik bleibt** (Punktschätzer besser, n.s.). **Sammelfrage k=3 bleibt** (gleiche Güte,
−0,66 Rückfragen). **Fragekontext: kein messbarer Effekt** auf hard-dev – Hypothese nicht bestätigt; vermutlich, weil
die Bench-Antworten selbsterklärend sind („Nein, er kann nicht gehen“) und die Absicherung gefragte Felder ohnehin
kennt. Bleibt drin (Sicherheit bei echten Kurzantworten „ja“/„nein“, kostet nichts) – als Grenze im Bericht nennen.

### V18 (Runde 9, 04:38 UTC, EXPLORATIV – nicht Teil der Endauswertung) Code-Regel „AF = 0 ⇒ atmet = nein“
Anlass: Fehleranalyse Runde 8 (J005-0, H105-0: „AF 0 / keine Atemzüge nach Freimachen“ → rot statt schwarz).
Änderung: pipelines/kern.py Parameter `af0_stillstand` (Default aus → alle End-Configs unverändert), Config
configs/kern-v5-af0.json = kern-v5 + af0_stillstand.
Hypothese: weniger Übertriage rot→schwarz, ohne neue verpasste Rote.
Primärmetrik: verpasste Rote (gepaart zu kern-v5: hard-dev r4-kern-v4-g4e4b-puls@hard-dev, hard2-dev r5-kern-v5@hard2-dev).
Kriterium „empfehlenswert für die App“: 0 zusätzliche verpasste Rote auf hard-dev + hard2-dev UND ≥ 1 Fall netto besser.
Risiko vorab benannt: falsch extrahierte AF = 0 bei atmendem Patienten → rot würde schwarz (Untertriage) – deshalb Kriterium 1.
Ergebnis fließt nur als explorative Empfehlung/Grenze in BERICHT, nie in die Test-Rangliste.
**V18 Ergebnis (04:55):** Regel bei kern-v5 redundant: alle 28 (hard-dev) + 19 (hard2-dev) AF-0-Fälle schon in der
Referenz schwarz; r9-kern-v5-af0 hard-dev 0,994 / 0/78 (= Ref., 0:0), hard2-dev 1,000 / 0/59 (Ref. 0,992; 1:0, p=1 –
J040-1 gelb, Unterschied durch AF-Extraktion „elf pro Minute“, NICHT durch die Regel → Nichtdeterminismus bei T=0).
Kriterium 2 formal +1, aber nicht regelbedingt → **kein Beleg für die Regel bei kern-v5**; keine Schäden (0 neue Verpasste).
Die AF-0-Fehler der Fehleranalyse Runde 8 (J005-0, H105-0) stammen aus **kern-v5-vs** → V18b.

### V18b (Runde 9, 04:57 UTC, EXPLORATIV) AF-0-Regel auf kern-v5-vs
configs/kern-v5-vs-af0.json = kern-v5-vs + af0_stillstand. Referenz r7-kern-v5-vs@hard2-dev bzw. kern-v5-vs@hard-dev (V17).
Hypothese/Kriterium wie V18: 0 zusätzliche verpasste Rote UND die AF-0-Fälle (schwarz) ≥ 1 netto besser.
**V18b Ergebnis (05:02):** r9-kern-v5-vs-af0 hard-dev = Referenz r7-kern-v5-vs (0:0, p=1), hard2-dev 0,983 / 0/59 =
Referenz (0:0). AF-0-Fälle: 27/28 bzw. 18/19 richtig – identisch mit und ohne Regel; H105-0 und J005-0 bleiben falsch
(rot statt schwarz). → **Kriterium verfehlt; Regel unwirksam.** Der Fehlermechanismus ist NICHT „AF = 0 extrahiert,
atmet offen/ja“ (die Regel hätte gegriffen), sondern die gebündelte Verifikation bestätigt „atmet = nein“ nicht bzw. AF 0
wird gar nicht als Zahl übernommen. Keine Empfehlung für die App; Parameter bleibt im Code (Default aus).
Nebenbefund: Unterschied J040-1 in V18 zeigt Nichtdeterminismus bei T = 0 (vLLM-Batching) → Einzelfall-Differenzen
zwischen Läufen sind teils Rauschen (gilt auch für Test-Vergleiche, deshalb McNemar + KI statt Einzelfälle).
