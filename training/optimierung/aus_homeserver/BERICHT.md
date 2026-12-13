# Sprach-Triage auf dem Handy: Extraktion + Code-Entscheidung schlägt größere Modelle

*Nachtprojekt 12./13.12.2026, Homeserver `~/triage-nacht`. Gerüst Runde 7 (03:31 UTC); Testzahlen aus der einmaligen Endauswertung (05:30–07:00 UTC, Labels `end-<cfg>@<set>`).*

## Abstract
Wir vergleichen auf einem neu gebauten, mehrsprachigen Dialog-Benchmark für mSTaRT-Sichtungstriage (**hard-test**, 250 Fälle /
75 Vorlagen-Familien, 118 rot, während der Entwicklung nie angesehen) eine Handy-taugliche Architektur **kern-v5** –
Gemma-4-E4B extrahiert nur Befunde (Zitat + ja/nein/nicht gesagt), der Code prüft Belege, verifiziert beruhigende **und**
alarmierende Werte mit Mikroprompts, entscheidet die Kategorie deterministisch nach Protokoll und wählt Rückfragen nach
Entscheidungswert – mit sieben vorregistrierten Baselines (MedGemma-2-E4B direkt im Dialog bzw. mit ganzem Text, aktuelle
App-Fallwahl, Team-Instruktion, Regeln, Qwen3-32B direkt im Dialog bzw. mit ganzem Text). Im Dialogmodus verpasst kern-v5
**0/118** rote Fälle (Genauigkeit 0,972 [0,948–0,988], 1,08 Rückfragen/Fall) gegenüber 4–47/118 der Baselines
(Genauigkeit ≤ 0,764); der Unterschied bei verpassten Roten ist gegen 6 von 7 Baselines signifikant (exakter McNemar,
Holm), nur gegen die Regel-Baseline nicht (0 vs. 4, p_Holm = 0,12; diese lässt 94 % der Fälle offen), bei der Genauigkeit
gegen alle 7 (p_Holm ≤ 2e-23). Dieselbe Pipeline in int4 (QAT) erreicht 0,988 / 0/118; mit dem offiziellen
`.litertlm`-Handyartefakt (CPU, offline) waren 40/40 Dev-Fälle identisch. Auf den Sekundärsets (sieben weitere Sprachen,
ASR-nahe Texte) verpasst kern-v5 1–2 rote Fälle (Zahlwörter/Doppelverneinung) ; auf zwei kurzen englischen Fremdsets mit START-Labels (synstarts, triagebench) ist kern-v5 dagegen **nicht** besser als die Baselines (viele offene Fälle, Protokoll- und Simulatorunterschiede) – siehe 5.1b und 7.

## 1. Einleitung / Problem
- Einsatz: Rettungskraft spricht am MANV-Ort zum Handy; App fragt nach, bis eine mSTaRT-Kategorie feststeht.
- Sicherheitskritisch ist **Untertriage**, v. a. **verpasste Rote** (rot → gelb/grün/schwarz). Primärmetrik.
- Randbedingungen: iPhone 17 Pro (12 GB RAM), Modell ≤ ~5 GB, LiteRT-LM oder MLX, offline.
- Ausgangslage: B1 (aktuelle App, `configs/base-fallwahl.json`) lässt das Modell den Fall wählen; Fable-Befunde: Frage
  ging nicht ans Modell, erste Frage immer „gehfähig“, keine logischen Schlüsse, Polaritätsfehler.
- Forschungsfragen F1–F6 (FORSCHUNG.md): Architektur, Fragepolitik, Modellfamilie/Größe, Finetuning vs. Prompting,
  Mehrsprachigkeit, Audio-Nähe.

## 2. Verwandte Arbeiten
- START (Benson et al. 1996) / mSTaRT (Kanz et al.; Checkliste 2025: AF < 10 oder > 30 → rot; Atemstillstand nach
  Freimachen der Atemwege → schwarz).
- Syn-STARTS (synthetische START-Fälle), TRIAGE-Benchmark (LLM-MCI-Triage, Kirshner et al.) – hier als Fremdtests.
- On-Device-LLMs: Gemma-4 (E2B/E4B, offizielle LiteRT-LM-Artefakte), MedGemma-2, Qwen3.5, Ministral-3, Phi-4-mini;
  LiteRT-LM, MLX.
- Muster „LLM extrahiert, Code entscheidet“ / Constrained Decoding / Verifikation per Mikroprompt (Self-Check).

## 3. Daten und Benchmark-Design
| Set | Fälle / Familien | Variante | Rolle | sha256 (bench/sha256.txt) |
|---|---|---|---|---|
| hard-dev | 172 / 50 | mstart2025 | Entwicklung | 44aa5494… |
| **hard-test** | 250 / 75 | mstart2025 | **Haupttest** | 4aaa46e9… |
| hard-dev-asr / hard-test-asr | 172 / 250 | mstart2025 | ASR-nahe Varianten (asr.py) | – |
| hard2-dev | 120 / 40 | mstart2025 | Generalisierung (7 neue Sprachen) | a1d3644a… |
| hard2-test | 191 / 60 | mstart2025 | Sekundärtest | ed0371ea… |
| te-train / te-dev / te-test | 1423 / 322 / 255 | feldkh | TriageEdge (Training/Dev/Test) | – |
| test50de | 50 | feldkh | deutsche TriageEdge-Adaption | – |
| synstarts / triagebench | 100 / 53 | start | Fremdtests | – |

- **Hard-Bench** (bench_hard.py, bench_hard2.py): Ground Truth = strukturierter Feldvektor → Label per `protokoll.py`;
  Opus schreibt nur Äußerungen + Reveal-Plan (was im ersten Satz steht, was nur auf Nachfrage, was „nicht geprüft“).
  Sprachen hard: de, en, tr, ar, uk, es; hard2: de, fr, pl, ru, fa, it, pt. Negationen, Zahlwörter, Korrekturen,
  irrelevante Infos, Minimalpaare, schwellennahe AF. Opus-Gegenprüfung; hard2: 89/400 Fälle verworfen.
- **Simulator** (sim_hard.py): beantwortet nur die gestellte Frage aus der strukturierten Wahrheit; Variante `sim_kurz`
  antwortet nur „ja/nein/Zahl“ (V14).
- **Protokollvarianten** (PROTOKOLL.md): mstart2025 (hard*), feldkh (TriageEdge: keine Atmung → rot, Stridor → rot),
  start (Syn-STARTS/TRIAGE). Jede Pipeline bekommt die Variante als Parameter.
- **Leakage-/Deckenbefund TriageEdge:** te-dev und test50de sind für alle kern-Varianten gesättigt (1,000, V7);
  der te-Simulator ist ein LLM mit Volltext (kann ungefragt nachliefern); Vorlagen-Familien wiederholen sich stark.
  → TriageEdge trennt Kandidaten nicht; Haupttest ist deshalb hard-test.

## 4. Methoden
### 4.1 Gewinnerarchitektur kern-v5 (`pipelines/kern.py`, `configs/kern-v5.json`)
Modell `google/gemma-4-E4B-it` (Handy: QAT-int4 / `gemma-4-E4B-it.litertlm`), temperature 0, max_tokens 600,
max. 6 Runden, Dialog `erster_satz`. Pro Äußerung:
1. **Feldweise Extraktion** (Prompt `SYSTEM`, JSON-Schema `schema()`): je Feld {zitat, wert ∈ ja/nein/nicht_gesagt},
   AF als Zahl; die zuletzt gestellte App-Frage geht mit ans Modell (`fragekontext`).
2. **Code-Prüfungen** (`pruefe`): Zitat wörtlich gesagt, Zahl im Zitat (`zahl_fix`), Konsistenz gehfähig vs. Alarmbefund
   (`geh_konsistenz`).
3. **Verifikation** per Mikroprompt (`VERIFY_SYS`, Antwort ja/nein/unklar): beruhigende Werte (`verifiziere`) und
   Alarmwerte (`verify_alarm`); nur „ja“ zählt, sonst bleibt das Feld offen. Puls nur bei tatsächlich getastetem
   Radialispuls (`puls_streng`).
4. **Zustand + Entscheidung im Code**: neue Werte überschreiben alte (Korrekturen), logischer Abschluss,
   `protokoll.label(variante)`; steht nur noch eine Kategorie offen → fertig.
5. **Fragepolitik** `wert`: offenes Feld mit minimaler erwarteter Zahl noch möglicher Kategorien, Sammelfrage bis k=3;
   Nachhaken einmal, dann überspringen.
Prompts wörtlich: `bericht/anhang_a_prompts.md` (Anhang A, automatisch aus pipelines/kern.py erzeugt).

### 4.2 Baselines
B0 MedGemma-2-E4B `direct` (Dialog + ganzer Text) · B1 `base-fallwahl` (aktuelle App) · B2 Team-Instruktion (`b2-team-frei`)
· B3 Regex-Regeln · B4 Qwen3-32B `direct` (Dialog + ganz; A100-80GB), zusätzlich Qwen3-14B.

### 4.3 Statistik
Cluster-Bootstrap über Familien (2000), gepaarte Differenzen, exakter McNemar (`vergleich.py`); Test: vorregistrierte
Primärfamilie (VE, FORSCHUNG.md) mit Holm über 7 Baselines; alles Weitere explorativ.

## 5. Ergebnisse
### 5.1 Haupttest (hard-test, konfirmatorisch; 250 Fälle, 118 rot; Labels end-<cfg>@hard-test, 0 technische Fehler)
| System | Genauigkeit [KI] | rot verpasst | Untertr. | Übertr.+offen | RQ | Holm-p rot / korrekt vs. K1 |
|---|---|---|---|---|---|---|
| **K1 kern-v5** | **0,972** [0,948–0,988] | **0/118** | 0 % | 2,8 % | 1,08 | – |
| K2 kern-v5-qat (int4) | 0,988 [0,972–1,0] | 0/118 | 0 % | 1,2 % | 1,11 | (explorativ) |
| K3 kern-v4 (MedGemma) | 0,956 [0,928–0,980] | 5/118 | 3,2 % | 1,2 % | 1,01 | (explorativ) |
| kern-v5 + FT-g4e4b | 0,988 [0,972–1,0] | 0/118 | 0 % | 1,2 % | 1,13 | (explorativ) |
| B0 MedGemma dialog | 0,456 [0,396–0,520] | 45/118 | 23,2 % | 31,2 % | 0 | 3,4e-13 / 9,8e-36 |
| B0 MedGemma ganzer Text | 0,764 [0,716–0,816] | 30/118 | 14,0 % | 9,6 % | 0 | 5,6e-9 / 3,1e-12 |
| B1 base-fallwahl | 0,660 [0,600–0,716] | 8/118 | 3,6 % | 30,4 % | 3,66 | 0,016 / 2e-23 |
| B2 Team-Instruktion | 0,532 [0,472–0,592] | 34/118 | 24,4 % | 22,4 % | 0,44 | 5,8e-10 / 2,5e-30 |
| B3 Regex | 0,480 [0,420–0,544] | 4/118 | 2,8 % | 49,2 % | 5,66 | **0,12 (n.s.)** / 1,3e-36 |
| B4 Qwen3-32B dialog | 0,484 [0,424–0,548] | 47/118 | 19,2 % | 32,4 % | 0 | 9,9e-14 / 8,6e-32 |
| B4 Qwen3-32B ganzer Text | 0,660 [0,600–0,720] | 31/118 | 12,4 % | 21,6 % | 0 | 3,7e-9 / 5,4e-19 |
| (Zusatz) Qwen3-14B dialog / ganz | 0,468 / 0,692 | 46 / 30 | 22,4 / 12,0 % | | 0 | – |

Ergebnis Primärhypothese (VE): K1 verpasst signifikant weniger Rote als 6 von 7 Baselines (Holm, exakter McNemar,
alle diskordanten Paare zugunsten K1); gegen B3 Regex nicht signifikant (0 vs. 4, p_Holm = 0,12) – B3 erkauft seine
niedrige Rotverfehlung aber mit 49 % Übertriage/offen und 5,7 Rückfragen/Fall; bei der Genauigkeit ist K1 allen 7
Baselines signifikant überlegen (p_Holm ≤ 2e-23). Konfidenzintervalle: Bootstrap über Fälle (lauf.py); Familien-
Bootstrap in ergebnisse/end/analyse_hard-test.txt. Kosten Endauswertung: siehe Abschnitt Kosten (kosten.sh).
### 5.1b Sekundärsets (explorativ, vorregistriert ohne Korrektur; Holm-Werte nur zur Orientierung)
- **hard2-test** (191 Fälle, 7 weitere Sprachen, 95 rot): K1 0,974, **2/95** rot verpasst; gleiche Holm-Familie wie 5.1:
  rot signifikant gegen 5/7 (n.s. gegen B1 Fallwahl 2 vs. 5 und B3 Regex 2 vs. 5, je p_Holm = 0,91), Genauigkeit gegen 7/7
  (p_Holm ≤ 1e-10). Beide verpassten Roten: J069-2/-3 (Italienisch, AF als Zahlwort „nove“/„trentatré“ → gelb).
- **hard-test-asr** (250, simulierte ASR-Fehler, 118 rot): K1 0,972, **1/118**; rot signifikant gegen 6/7 (n.s. gegen B3,
  1 vs. 4), Genauigkeit 7/7. Verpasst: H084-2 (Arabisch, Doppelverneinung „nicht dass sie nicht atmet, 12/min“ → schwarz).
- **sim_kurz** (Sanitäter antwortet nur „ja“/„nein“/Zahl) auf hard-test: K1 0,976 / 0/118, K2 0,992 / 0/118, B1 0,552 / 6/118 (4,56 Rückfragen/Fall).
- Offene Fälle (Rundenlimit) bei K1 auf hard2-test/-asr sind alle vorläufig rot (Endausgabe = vorläufig) und zählen daher nicht als verpasst;
  Ursache meist eine Verify-Stufe, die eindeutige Kurzantworten („Nö, läuft nicht.“) nicht bestätigt.
- Familien-Metrik hard-test (Anteil Familien mit allen Fällen richtig, Familien-Bootstrap): K1 0,907
  [0,840–0,973], K2 0,960, FT-g4e4b 0,960, K3 0,867, beste Baseline 0,400 (B0 ganz); `ergebnisse/end/analyse_hard-test.txt`.
- **Fremdsets synstarts (100, START, 25 rot) und triagebench (53, START, 21 rot): hier ist kern-v5 NICHT besser.**
  synstarts: K1 0,780, **3/25** rot verpasst, 16 Fälle offen; beste Baseline B4 Qwen3-32B ganzer Text 0,920, 0/25.
  triagebench: K1 0,472, 1/21, **36/53 offen** (alle vorläufig rot → 26 Übertriagen); B0 ganz 0,698, 1/21. Keine der
  Holm-Vergleiche dort signifikant (kleine n). Vorläufige Fehleranalyse (06:27, nicht abschließend): (a) beide Sets haben
  kurze englische Einzeiler-Vignetten ohne Dialogplan; der alte Simulator (`simuliere`, nicht sim_hard) beantwortet
  Rückfragen teils widersprüchlich (z. B. „trapped under debris, severe difficulty breathing“ → Simulator: „kann selbst
  gehen, AF 35“ → grün); (b) **echte Pipeline-Schwäche:** Erster Satz „not breathing“, Fortsetzung (erst im zweiten Satz)
  „after opening the airway … breathing at 35/min“ → Label rot; kern-v5 entscheidet nach dem ersten Satz sofort schwarz,
  **ohne nach dem Freimachen der Atemwege zu fragen** (2 der 3 verpassten Roten auf synstarts; ähnlich der eine auf triagebench: „not breathing spontaneously“, Intubationsversuch, Datensatz-Label rot) –
  sicherheitsrelevant (rot → schwarz); (c) viele Felder fehlen und werden auch auf Nachfrage nicht geliefert → Rundenlimit → offen/vorläufig rot.
  Konsequenz: Die Überlegenheit von kern-v5 ist für **dialogische, mSTaRT-artige** Sanitäter-Äußerungen (hard-*, test50de)
  belegt, nicht für knappe englische Fremd-Vignetten mit anderem Labelstandard. Für die App heißt das: vor „schwarz“ muss
  explizit „Atmet sie nach Freimachen der Atemwege?“ gefragt werden (in mSTaRT vorgesehen; in kern-v5 fehlt diese Pflicht-
  rückfrage, wenn „atmet nicht“ ohne Atemwegsangabe kommt) – wichtigste Korrektur vor einem Einsatz, nach der Nacht zu prüfen.
- **test50de** (50, de): K1–K3 und FT alle 1,000 / 0/18; signifikant gegen B0 dialog, B2, B4 dialog (rot, Holm), Genauigkeit
  zusätzlich gegen B1, B3, B4 ganz.
- **te-test** (255, TriageEdge, Variante feldkh, 110 rot): K1 1,000 / 0/110, K3 1,000, K2 0,992; Baselines 0/110 (B3, 6 Rückfragen/Fall,
  Genauigkeit 0,431) bis 70/110 (Qwen3-32B dialog); beste Baseline B0 ganz 0,914 / 22/110, B1 0,800 / 0/110 (4,13 RQ); rot sig. gegen 5/7 (n.s. B1, B3: je 0 vs. 0), Acc 7/7. (TriageEdge ist für kern nahe Decke.)
- **sim_kurz / vs auf hard2-test:** K1 sim_kurz 0,995 / 0/95, K2 sim_kurz 0,974 / 0/95, B1 sim_kurz 0,545 / 3/95 (5,07 RQ);
  kern-v5-vs 0,963 / 2/95 (gleiche zwei it. Fälle wie K1).
- Technische Fehler in der gesamten Endauswertung: **0** (keine Wiederholungen nötig).
- Vollständige Tabellen aller Sekundärsets (Generator `sekundaer_tabelle.py`, aus ergebnisse.jsonl):

<!-- SEK-TAB -->
**hard2-test**

| System | n | Genauigkeit [KI] | rot verpasst | Untertr. | RQ |
|---|---|---|---|---|---|
| K1 kern-v5 | 191 | 0,974 [0,953–0,995] | 2/95 | 1,0 % | 1,18 |
| K2 qat | 191 | 0,979 [0,958–0,995] | 1/95 | 0,5 % | 1,16 |
| K3 kern-v4 | 191 | 0,969 [0,942–0,990] | 2/95 | 1,0 % | 1,10 |
| FT-g4e4b | 191 | 0,995 [0,984–1,000] | 0/95 | 0,0 % | 1,19 |
| B0 dialog | 191 | 0,503 [0,440–0,576] | 36/95 | 20,4 % | 0,00 |
| B0 ganz | 191 | 0,749 [0,686–0,806] | 26/95 | 15,7 % | 0,00 |
| B1 | 191 | 0,654 [0,586–0,723] | 5/95 | 2,6 % | 4,12 |
| B2 | 191 | 0,571 [0,503–0,644] | 27/95 | 21,5 % | 0,52 |
| B3 | 191 | 0,492 [0,424–0,571] | 5/95 | 2,6 % | 5,72 |
| B4 dialog | 191 | 0,539 [0,466–0,607] | 31/95 | 17,3 % | 0,00 |
| B4 ganz | 191 | 0,728 [0,665–0,791] | 15/95 | 8,4 % | 0,00 |
| Q14B dialog | 191 | 0,555 [0,487–0,623] | 29/95 | 17,8 % | 0,00 |
| Q14B ganz | 191 | 0,691 [0,628–0,754] | 18/95 | 10,5 % | 0,00 |
| K1 sim_kurz | 191 | 0,995 [0,984–1,000] | 0/95 | 0,0 % | 1,15 |
| K2 sim_kurz | 191 | 0,974 [0,948–0,995] | 0/95 | 0,0 % | 1,16 |
| B1 sim_kurz | 191 | 0,545 [0,471–0,618] | 3/95 | 1,6 % | 5,07 |
| K1 vs | 191 | 0,963 [0,937–0,990] | 2/95 | 1,0 % | 1,15 |

**hard-test-asr**

| System | n | Genauigkeit [KI] | rot verpasst | Untertr. | RQ |
|---|---|---|---|---|---|
| K1 kern-v5 | 250 | 0,972 [0,952–0,992] | 1/118 | 0,4 % | 1,12 |
| K2 qat | 250 | 0,972 [0,948–0,992] | 1/118 | 0,4 % | 1,12 |
| K3 kern-v4 | 250 | 0,960 [0,936–0,984] | 4/118 | 2,4 % | 1,02 |
| FT-g4e4b | 250 | 0,988 [0,972–1,000] | 0/118 | 0,0 % | 1,16 |
| B0 dialog | 250 | 0,432 [0,376–0,492] | 46/118 | 22,4 % | 0,00 |
| B0 ganz | 250 | 0,724 [0,672–0,780] | 32/118 | 14,8 % | 0,00 |
| B1 | 250 | 0,644 [0,584–0,704] | 9/118 | 4,4 % | 3,71 |
| B2 | 250 | 0,552 [0,496–0,616] | 27/118 | 21,2 % | 0,52 |
| B3 | 250 | 0,480 [0,420–0,544] | 4/118 | 2,8 % | 5,66 |
| B4 dialog | 250 | 0,460 [0,396–0,524] | 47/118 | 19,2 % | 0,00 |
| B4 ganz | 250 | 0,664 [0,604–0,724] | 29/118 | 11,6 % | 0,00 |
| Q14B dialog | 250 | 0,464 [0,404–0,528] | 39/118 | 19,2 % | 0,00 |
| Q14B ganz | 250 | 0,664 [0,608–0,724] | 33/118 | 13,6 % | 0,00 |

**te-test**

| System | n | Genauigkeit [KI] | rot verpasst | Untertr. | RQ |
|---|---|---|---|---|---|
| K1 kern-v5 | 255 | 1,000 [1,000–1,000] | 0/110 | 0,0 % | 1,46 |
| K2 qat | 255 | 0,992 [0,980–1,000] | 0/110 | 0,0 % | 1,38 |
| K3 kern-v4 | 255 | 1,000 [1,000–1,000] | 0/110 | 0,0 % | 1,35 |
| FT-g4e4b | 255 | 1,000 [1,000–1,000] | 0/110 | 0,0 % | 1,52 |
| B0 dialog | 255 | 0,816 [0,769–0,863] | 37/110 | 14,9 % | 0,00 |
| B0 ganz | 255 | 0,914 [0,875–0,949] | 22/110 | 8,6 % | 0,00 |
| B1 | 255 | 0,800 [0,745–0,847] | 0/110 | 0,4 % | 4,13 |
| B2 | 255 | 0,812 [0,761–0,859] | 20/110 | 18,0 % | 1,50 |
| B3 | 255 | 0,431 [0,377–0,490] | 0/110 | 0,0 % | 6,00 |
| B4 dialog | 255 | 0,620 [0,561–0,678] | 70/110 | 29,4 % | 0,00 |
| B4 ganz | 255 | 0,612 [0,549–0,671] | 46/110 | 18,0 % | 0,00 |
| Q14B dialog | 255 | 0,682 [0,627–0,737] | 48/110 | 25,5 % | 0,00 |
| Q14B ganz | 255 | 0,667 [0,608–0,722] | 44/110 | 17,3 % | 0,00 |

**synstarts**

| System | n | Genauigkeit [KI] | rot verpasst | Untertr. | RQ |
|---|---|---|---|---|---|
| K1 kern-v5 | 100 | 0,780 [0,690–0,850] | 3/25 | 4,0 % | 1,28 |
| K2 qat | 100 | 0,790 [0,700–0,860] | 3/25 | 4,0 % | 1,27 |
| K3 kern-v4 | 100 | 0,790 [0,700–0,870] | 3/25 | 5,0 % | 1,17 |
| FT-g4e4b | 100 | 0,770 [0,680–0,840] | 1/25 | 3,0 % | 1,48 |
| B0 dialog | 100 | 0,670 [0,580–0,760] | 0/25 | 2,0 % | 0,00 |
| B0 ganz | 100 | 0,840 [0,770–0,910] | 1/25 | 3,0 % | 0,00 |
| B1 | 100 | 0,520 [0,430–0,610] | 0/25 | 0,0 % | 4,47 |
| B2 | 100 | 0,800 [0,720–0,870] | 6/25 | 11,0 % | 1,99 |
| B3 | 100 | 0,250 [0,170–0,330] | 0/25 | 0,0 % | 6,00 |
| B4 dialog | 100 | 0,780 [0,690–0,860] | 2/25 | 3,0 % | 0,00 |
| B4 ganz | 100 | 0,920 [0,860–0,970] | 0/25 | 0,0 % | 0,00 |
| Q14B dialog | 100 | 0,680 [0,590–0,770] | 0/25 | 2,0 % | 0,00 |
| Q14B ganz | 100 | 0,790 [0,710–0,870] | 0/25 | 0,0 % | 0,00 |

**triagebench**

| System | n | Genauigkeit [KI] | rot verpasst | Untertr. | RQ |
|---|---|---|---|---|---|
| K1 kern-v5 | 53 | 0,472 [0,340–0,604] | 1/21 | 1,9 % | 2,34 |
| K2 qat | 53 | 0,509 [0,377–0,641] | 2/21 | 3,8 % | 2,30 |
| K3 kern-v4 | 53 | 0,528 [0,396–0,660] | 1/21 | 1,9 % | 2,23 |
| FT-g4e4b | 53 | 0,491 [0,358–0,623] | 2/21 | 3,8 % | 2,49 |
| B0 dialog | 53 | 0,547 [0,415–0,679] | 4/21 | 11,3 % | 0,00 |
| B0 ganz | 53 | 0,698 [0,566–0,811] | 1/21 | 3,8 % | 0,00 |
| B1 | 53 | 0,604 [0,472–0,736] | 1/21 | 1,9 % | 4,57 |
| B2 | 53 | 0,528 [0,396–0,679] | 6/21 | 15,1 % | 3,72 |
| B3 | 53 | 0,396 [0,264–0,528] | 0/21 | 0,0 % | 6,00 |
| B4 dialog | 53 | 0,509 [0,396–0,641] | 5/21 | 9,4 % | 0,00 |
| B4 ganz | 53 | 0,566 [0,434–0,698] | 2/21 | 3,8 % | 0,00 |
| Q14B dialog | 53 | 0,547 [0,415–0,679] | 4/21 | 7,5 % | 0,00 |
| Q14B ganz | 53 | 0,623 [0,491–0,755] | 2/21 | 3,8 % | 0,00 |

**test50de**

| System | n | Genauigkeit [KI] | rot verpasst | Untertr. | RQ |
|---|---|---|---|---|---|
| K1 kern-v5 | 50 | 1,000 [1,000–1,000] | 0/18 | 0,0 % | 1,78 |
| K2 qat | 50 | 1,000 [1,000–1,000] | 0/18 | 0,0 % | 1,84 |
| K3 kern-v4 | 50 | 1,000 [1,000–1,000] | 0/18 | 0,0 % | 1,74 |
| FT-g4e4b | 50 | 1,000 [1,000–1,000] | 0/18 | 0,0 % | 1,94 |
| B0 dialog | 50 | 0,640 [0,500–0,760] | 8/18 | 24,0 % | 0,00 |
| B0 ganz | 50 | 0,900 [0,820–0,980] | 3/18 | 10,0 % | 0,00 |
| B1 | 50 | 0,720 [0,600–0,840] | 0/18 | 0,0 % | 4,12 |
| B2 | 50 | 0,460 [0,320–0,600] | 15/18 | 52,0 % | 1,72 |
| B3 | 50 | 0,360 [0,240–0,500] | 0/18 | 0,0 % | 6,00 |
| B4 dialog | 50 | 0,680 [0,540–0,800] | 8/18 | 22,0 % | 0,00 |
| B4 ganz | 50 | 0,780 [0,660–0,900] | 0/18 | 0,0 % | 0,00 |
| Q14B dialog | 50 | 0,620 [0,500–0,760] | 5/18 | 12,0 % | 0,00 |
| Q14B ganz | 50 | 0,760 [0,620–0,880] | 4/18 | 8,0 % | 0,00 |

<!-- /SEK-TAB -->


### 5.2 Dev-Ergebnisse (hard-dev, 172 Fälle, 78 rot) – explorativ
| System (Label) | Genauigkeit [KI] | rot verpasst | Untertr. | Übertr. | RQ |
|---|---|---|---|---|---|
| **kern-v5** (r4-kern-v4-g4e4b-puls) | **0,994** [0,983–1,0] | **0/78** | 0 % | 0,6 % | 1,10 |
| kern-v5 QAT-int4 (r4-kern-v5-qat) | 0,988 [0,971–1,0] | 0/78 | 0 % | 1,2 % | 1,13 |
| kern-v4 MedGemma (r2-kern-v4) | 0,971 [0,948–0,994] | 1/78 | 1,7 % | 1,2 % | 1,02 |
| B0 direct dialog (r1-b0-direct-dialog) | 0,407 [0,343–0,483] | 31/78 | 21,5 % | 37,8 % | 0 |
| B0 direct ganzer Text (r1-b0-direct-ganz) | 0,773 [0,715–0,831] | 14/78 | 9,9 % | 12,8 % | 0 |
| B1 base-fallwahl (r1-base-fallwahl) | 0,610 [0,541–0,686] | 6/78 | 5,2 % | 33,7 % | 4,10 |
| B2 Team-Instruktion (r1-b2-team-frei) | 0,570 [0,494–0,645] | 23/78 | 21,5 % | 21,5 % | 0,51 |
| B3 Regex (r1-b3-regex) | 0,459 [0,390–0,535] | 2/78 | 1,7 % | 52,3 % | 5,67 |
| B4 Qwen3-32B dialog (r5-b4-q32b-direct-dialog) | 0,465 [0,390–0,546] | 32/78 | 19,2 % | 34,3 % | 0 |
| B4 Qwen3-32B ganz (r5-b4-q32b-direct-ganz) | 0,669 [0,599–0,738] | 14/78 | 8,1 % | 25,0 % | 0 |
Vorbehalt: kern v3–v5 wurden an hard-dev-Fehlern entwickelt → optimistisch. hard2-dev (nicht zur Entwicklung genutzt):
kern-v5 0,992 [0,975–1,0], 0/59; B0 dialog 0,400 (34/59), B0 ganz 0,767 (15/59), B1 0,625 (7/59, 59 % offen),
B2 0,483 (23/59), B3 0,500 (2/59, 96 % offen), B4 Qwen3-32B dialog 0,458 (33/59) / ganz 0,675 (13/59); kern-v5 vs. jede
Baseline McNemar korrekt p ≤ 1e-7 (V16).

### 5.3 Entwicklungsweg und Ablationen (F1/F2)
- kern-v1/v2 → v3 (verify_alarm) → v4 (Konsistenz, Zahl-Fix) → v5 (puls_streng): 0,919 → 0,965 → 0,971 → 0,994 (V1–V4, V11).
- V6 (Gemma-4-E4B): nur beide Verify-Stufen signifikant (ohne verify −7,6 Pkt., p=0,00024; ohne verify_alarm −5,2,
  p=0,0039); Sammelfrage halbiert Rückfragen (1,94 → 1,09).
- V14: Bei knappen Antworten („ja/nein/Zahl“) ist **Fragekontext essenziell**: ohne 0,721 / 9/78 verpasst vs. 0,994 / 0/78
  (McNemar 0:47, p=1e-14) – korrigiert den Nullbefund aus V1/V6 (Simulator-Artefakt). B1 fällt auf 0,494 (80 % offen).
- V9/V13/V17: gebündelte Verifikation spart 31–34 % Aufrufe (6,2 → 4,1–4,3/Fall). Auf kern-v5 (V17, vorregistriert)
  0/78 und 0/59 verpasste Rote, −1,2 / −0,8 Pkt. (nur Übertriage, n.s.) → Latenzvariante kern-v5-vs, explorativ auf
  Test: hard-test 0,964 / 0/118 (K1 0,972), hard2-test 0,963 / 2/95 (K1 0,974 / 2/95) – gleichwertig bei rot. Lazy Verify bringt nichts zusätzlich.
- **V16 (hard2-dev, nicht zur Entwicklung genutzt):** ohne verify 0,933 (−5,8, 7:0, p=0,016), ohne verify_alarm 0,958
  (−3,3, p=0,125), Reihenfolge 1,000 (≈); Kurzantworten ohne Fragekontext 0,675 vs. 1,000 (39:0, p=4e-12; +3 verpasste
  Rote) → Verify gerichtet repliziert, Fragekontext signifikant repliziert, Entscheidungswert-Politik ohne Effekt.
- **V18/V18b (explorativ, negativ):** Code-Regel „AF = 0 ⇒ atmet = nein“ – auf kern-v5 redundant (alle 47 AF-0-Fälle
  auf hard-dev/hard2-dev schon richtig), auf kern-v5-vs ohne Wirkung (H105-0/J005-0 bleiben rot statt schwarz; 0:0 auf
  beiden Sets). Die Restfehler der gebündelten Verifikation sind Übertriage (sichere Richtung) und kommen nicht aus
  der AF-Zahl. Labels r9-kern-v5-af0@…, r9-kern-v5-vs-af0@….
Detailtabellen der Ablationen: FORSCHUNG.md (V6, V14, V16).

### 5.4 Modellvergleich (F3) – alle in kern-v4, hard-dev
| Modell | Größe Handy | Format | Genauigkeit | rot verpasst | RQ |
|---|---|---|---|---|---|
| Gemma-4-E4B | ~3,7 GB (.litertlm int4) | LiteRT-LM | 0,994 | 1/78 (v5: 0/78) | 1,09 |
| MedGemma-2-E4B | ~3–4 GB int4 | LiteRT-LM (Export prüfen) | 0,971 | 1/78 | 1,02 |
| Qwen3.5-4B | ~2,5 GB 4-bit | MLX | 0,959 | 1/78 | 1,15 |
| Gemma-4-E2B | ~2 GB | LiteRT-LM | 0,959 | 2/78 | 1,12 |
| Ministral-3-3B | ~2 GB | MLX | 0,913 | 1/78 | 1,34 |
| Phi-4-mini | ~2,3 GB | MLX | 0,733 | 7/78 | 1,45 |
| Qwen3-14B (nicht Handy) | – | – | 0,994 | 0/78 | 1,12 |
Qwen3.5-2B, Llama-3.2-3B < 0,6 auf n=20; Gemma-3n-E4B auf Modal nicht lauffähig. **Architektur schlägt Größe**:
4B im kern 0,994 vs. Qwen3-32B direct 0,465–0,669.

### 5.5 Finetuning (F4)
LoRA r16 auf te-train-abgeleiteten Extraktionszügen (3310/360), Transfer auf hard-dev:
Gemma-4-E2B 0,948 / 0/78 (Basis 0,959 / 2/78, n.s.); Qwen3.5-4B 0,977 / 1/78 (Basis 0,959, +1,7, p=0,375);
Ministral-3-3B nicht ladbar; MedGemma-2-E4B 0,994 / 1/78 (Basis 0,971, +2,3 [+0,6; +4,7], McNemar 0:4 p=0,125); Gemma-4-E4B (kern-v4) 0,994 = Basis; Gemma-4-E4B mit kern-v5 1,000 / 0/78 (kern-v5 0,994, p=1); hard2-dev alle 0/59, 0,992–1,000 (Labels r8-kern-v4-ft-*, r8-kern-v5-ft-g4e4b). Fazit: FT schadet nicht, hilft schwächeren Basismodellen tendenziell (MedGemma, Qwen), aber nirgends signifikant – die Architektur macht den Hauptteil. FT-g4e4b (kern-v5) auf Test (explorativ): hard-test 0,988 / 0/118, hard2-test 0,995 / 0/95, hard-test-asr 0,988 / 0/118, te-test 1,000, test50de 1,000, synstarts 0,770 / 1/25, triagebench 0,491 / 2/21 – auf den eigenen Sets tendenziell ≥ K1, aber nicht signifikant geprüft; Empfehlung bleibt ohne FT (einfacherer Exportweg).

### 5.6 Robustheit (F5/F6) und Handy-Machbarkeit
- ASR-nahe Texte (V10): 0,983 / 0/78. Neue Sprachen (V12): alle 6 neuen Sprachen 100 %.
- Quantisierung (V8): QAT-int4 0,988 / 0/78.
- Offizielles Handy-Artefakt (V15, `gemma-4-E4B-it.litertlm`, LiteRT-LM auf Server-CPU, komplett offline): 20/20
  richtig, 0/8 Rote verpasst, 0 technische Fehler, identisch zu bf16/int4 auf Modal. Latenz CPU (Obergrenze):
  Extraktion Median 33,8 s, Verify 9,2 s, 6,2 Aufrufe ≈ 105 s/Fall → auf dem Handy GPU-Backend + gebündelte
  Verifikation nötig. Mehrsprachig (V15b, hard2-dev n20, de/pl/it): 20/20 identisch zu Modal bf16, 0/14 rot verpasst, 0 technische Fehler (Label r7-handy-litert-kern-v5@hard2-dev-n20; keine nicht-lateinische Schrift in der Stichprobe).

## 6. Diskussion
(1) **Sicherheit kommt aus der Architektur, nicht aus der Modellgröße.** Gleiches Modell (MedGemma-2-E4B) verpasst direkt
45/118 Rote (B0 dialog), in der kern-Architektur 5/118 (K3 kern-v4); ein 8-mal größeres Modell (Qwen3-32B) direkt 47/118.
Selbst mit dem ganzen Text auf einmal (kein Dialog) bleiben die direkten Modelle bei 30–31/118. Der Engpass ist nicht
Wissen über mSTaRT, sondern zuverlässiges Lesen einzelner Befunde aus gesprochener, verneinter, mehrsprachiger Sprache
plus konsequentes Anwenden des Baums – Letzteres macht Code fehlerfrei.
(2) **Beide Verify-Stufen** (beruhigend und alarmierend) und der **Fragekontext** waren auf Dev die größten Einzelbeiträge
(Abschnitt 5.3); bei knappen Sanitäter-Antworten („nein“) ist der Fragekontext Pflicht.
(3) **Modellwahl:** Gemma-4-E4B war in derselben Pipeline besser als MedGemma-2-E4B (K1 vs. K3: 0 vs. 5/118 rot verpasst)
und hat einen offiziellen LiteRT-LM-Export; int4 (QAT) kostet nichts messbar.
(4) **Finetuning** brachte auf Dev und Test keinen signifikanten Zusatznutzen (Decke); der Aufwand lohnt bei dieser
Datenlage nicht.
(5) **Restfehler** (Sekundärsets) sind konservativ verteilt: meist „offen“ bzw. Übertriage; die wenigen verpassten Roten
gehen auf Zahlwörter in Fremdsprachen (it. „nove“, „trentatré“) und doppelte Verneinung im ASR-Arabisch zurück, und die
Verify-Stufe bestätigt mitunter eindeutige Kurzantworten („Nö, läuft nicht.“) nicht → Fall bleibt offen (vorläufig rot, also sicher, aber mit unnötigen Rückfragen).
Diese Muster sind konkrete Ansatzpunkte (Zahlwort-Normalisierung im Code, Verify mit Fragekontext), wurden aber nach
der Vorregistrierung bewusst nicht mehr eingebaut.

## 7. Grenzen
Synthetische Fälle (Opus-Generator, Generatorbias), simulierter Sanitäter, kein Audio-Ende-zu-Ende, simulierte
(bedeutungserhaltende) ASR-Fehler, kein klinischer Nachweis; Latenz nur Server/CPU-Proxy; Dev-Optimismus (v3–v5 an
hard-dev-Fehlern entwickelt); hard/hard2 nahe Decke für kern-v5. Leichter Nichtdeterminismus trotz Temperatur 0 (vLLM-Batching; z. B. J040-1
  in V18 einmal richtig, einmal offen) → Einzelfall-Unterschiede zwischen Läufen sind teils Rauschen.

Externe Validität: Auf den Fremdsets synstarts/triagebench (englische Kurz-Vignetten, START-Labels, alter Simulator)
war kern-v5 nicht besser als die Baselines; die Belege gelten für mSTaRT-artige Dialoge aus dem eigenen Benchmark-Generator.

## 8. Empfehlung für die App
**kern-v5** (`configs/kern-v5.json`, `pipelines/kern.py`) mit **`gemma-4-E4B-it.litertlm`** (int4, 3,66 GB, passt in
12 GB) via LiteRT-LM, JSON-Constrained-Decoding. Die Pipeline-Logik (Belegprüfung, Verify-Mikroprompts, Zustand,
Protokoll-Entscheidung, Fragepolitik `wert` mit Sammelfragen k = 3, Stopp sobald nur eine Kategorie offen) wird in Swift
portiert; Prompts siehe Anhang A. Die App-Frage wird immer mit an das Modell geschickt (Fragekontext). Für Latenz:
gebündelte Verifikation (`kern-v5-vs`, −34 % Aufrufe, Test 0/118, Genauigkeit 0,964) und Handy-GPU-Backend; die
CPU-Messung (≈ 105 s/Fall) ist nur eine Obergrenze. Offene Fälle zeigen vorläufig die schwerste noch mögliche Kategorie (Endauswertung, alle kern-Läufe:
242/258 offene Fälle vorläufig rot, 16 gelb – nur wo rot bereits ausgeschlossen war, nie bei einem roten Fall;
Endausgabe = kategorie, sonst vorläufig – wie in der App). Vor einem Einsatz: **Pflichtrückfrage Atemweg vor schwarz** (Abschnitt 5.1b), echte Audioaufnahmen, Zahlwort-Normalisierung je Sprache,
klinische Validierung.

## Anhang
A. Prompts: bericht/anhang_a_prompts.md (SYSTEM, VERIFY_SYS, POSITIV/NEGATIV, FRAGE, Config) · B. Configs (configs/*.json) ·
C. Kosten (nur echte Modal-Abrechnung, ./kosten.sh): **31,39 $ gesamt** für die Nacht (Budget 95 $), davon Endauswertung (05:12 Rauchtest – 06:39, 99 Läufe = 13 Configs × 7 Testsets + 8 Nachträge) ≈ 15,3 $ (16,13 $ um 05:02 → 31,39 $ um 06:39). Pro-Lauf-Beträge in ergebnisse.jsonl sind ~4× zu hoch (parallele Anfragen) und nur relativ zu lesen · D. Label-Verzeichnis (ergebnisse.jsonl) ·
E. Datensatz-Hashes (bench/sha256.txt) · Diagramme: bericht/pareto_test.png (Haupttest), pareto_dev.png, modelle.png, ablation.png (bericht/plots.py) · F. Auswertungen je Testset: ergebnisse/end/analyse_<set>.txt (nach_welle.sh, holm_end.py, vergleich.py, familien.py), Sekundärtabellen: sekundaer_tabelle.py.
G. Betrieb: CAMP-Cluster geräumt (~/triage-ft gelöscht 04:34; letzter Aufräumjob 34507 auf nicht verfügbarem Knoten koblenz um 06:27 storniert → /tmp-Cache auf koblenz evtl. noch vorhanden). LoRA-Adapter in modelle/adapter/, Merged-Modelle privat auf HF (Acreturs/triage-kern-*). **Sicherheitshinweis:** Ein HF-Token stand in einer sbatch-SubmitLine → Token rotieren.
H. Ablauf Endauswertung: Wellen 2/3 wurden aus Zeitgründen vorgezogen bzw. parallel gestartet (endauswertung_rest.sh, welle3_jetzt.sh); Configs × Sets unverändert, jede Config genau einmal pro Set, keine Code-/Config-Änderung nach dem ersten Testlauf.
