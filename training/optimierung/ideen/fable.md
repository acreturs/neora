# Ideen Nacht-Experimente: On-Device-Sprach-Triage (Fable)

Grundlage: BRIEFING.md sowie `fallwahl.py`, `frei.py`, `dialog.py`, `metrics.py`, `knowledge/faelle.json` (nur gelesen, nichts ausgeführt).
Kosten- und Effektangaben sind Schätzungen, keine Messwerte.

## Kurzfassung

Der Dialogmodus verliert vermutlich weniger am Modell als am deterministischen Drumherum: Fragereihenfolge, fehlende logische Schlüsse, fehlender Fragekontext, Rundenlimit.
Das ist billig zu beheben und ohne Finetuning messbar. Meine drei Wetten:

- **★ Wette 1 = Idee 1:** Benchmark aus strukturierter Ground Truth mit Orakel-Zerlegung und Persona-Simulator. Ohne ihn ist mit n=50 nichts belegbar.
- **★ Wette 2 = Ideen 2–4:** Dialogkern in Code neu: logischer Abschluss, Rot-Kurzschluss, optimale Fragepolitik, Sammelfrage, deterministischer Antwort-Parser.
- **★ Wette 3 = Ideen 5–6:** Feldweise Extraktion ohne Fallwahl, dazu asymmetrische Absicherung (nur Herabstufungen kosten eine Bestätigung).

LoRA (Idee 11) erst danach und nur, wenn der Export-Rauchtest (Idee 10) durchläuft.

## Befunde aus dem Code (erklären einen Teil der 40–72 %)

1. **Die gestellte Frage geht nicht ans Modell.** `run_fallwahl` schickt nur `{"bisher_bestaetigt", "gesagt"}`. `_gefragt` bleibt im State.
   Antwortet der Sanitäter „Ja“ oder „nee, nichts zu tasten“, kann das Modell es keinem Punkt zuordnen.
   Der Orakel-Simulator verdeckt das, weil er „Ja, Radialispuls tastbar.“ antwortet. Mit LLM-Sanitäter oder echten Menschen schlägt es durch.
2. **Erste Frage ist fast immer „gehfähig?“,** auch wenn schon „AF 40, kein Puls“ gesagt wurde.
   Alle R-Fälle verlangen `gehfaehig=false`, und `bewerte` fragt den ersten offenen Punkt in `reihenfolge`. Daher 3 Fragen bis Rot, wo 0–1 reichen.
3. **Keine logischen Schlüsse.** `atemfrequenz=36` setzt `atmet` nicht auf true. S1 (schwarz) bleibt „möglich“, also wird weitergefragt.
4. **Rundenlimit ist zu knapp für Gelb.** Y1 braucht alle 6 Punkte, `simuliere` erlaubt 6 Schritte, also höchstens 5 Antworten.
   Ein verworfenes Zitat oder ein Nachhaken, und der Fall endet offen. `metrics.py` wertet dann `vorlaeufig` (bei fallwahl: Rot) als Übertriage-Fehler.
   In den Logs prüfen: Anteil der Fehler mit `ergebnis is None`.
5. **Polarität wird in `fallwahl.py` nicht geprüft.** Sichtbar ist nur: Zitat wurde gesagt, Zahl passt.
   „Radialispuls nicht tastbar“ mit `wert=true` und korrektem Zitat ginge durch. Das ist ein direkter Weg zu rot→gelb. (`checks.py` habe ich nicht gelesen.)
6. **Schema-Reihenfolge `wortlaut, fall, belege`:** Das Modell legt sich auf den Fall fest, bevor es Belege schreibt (Ankereffekt).
   Bei Texteingabe gibt es zusätzlich den ganzen Wortlaut noch einmal aus (Latenz).
7. **G1 gewinnt gegen alles:** gehfähig plus spritzende Blutung ergibt laut Tabelle Grün (R1 verlangt `gehfaehig=false`).
   Gegen die offizielle mSTaRT-Vorlage prüfen. Die Datei verlangt das selbst im `hinweis`.
8. **Audio:** Ohne unabhängiges Transkript werden Zitate gegen den Wortlaut des Modells geprüft. Die Prüfung ist dann zirkulär.

## Experimente, priorisiert

### 1. ★ Benchmark „Dialog-500“ aus strukturierter Ground Truth
- **Hypothese:** Die jetzigen Zahlen mischen Extraktions-, Politik- und Simulatorfehler. n=50 ohne Schwarz trägt keine Aussage.
- **Umsetzung:**
  - Feldvektor würfeln (6 Punkte, AF gehäuft bei 28–32). Das Label kommt aus `bewerte`, ist also per Konstruktion korrekt.
  - Pro Fall ein „Reveal-Plan“: was steht im ersten Satz, was weiß der Sanitäter ungefragt, was muss er erst messen.
  - Opus schreibt nur die Äußerungen, nie das Label. Kategorie-Wörter (rot, gelb, SK I) im Text verbieten und per Regex prüfen.
  - Simulator-Personas: knapp („ja“), beantwortet eine andere Frage, liefert Zusatzinfos, „hab ich nicht gezählt“, korrigiert sich,
    Laienwörter („schnauft wie verrückt“), Zahlwörter („um die dreißig“), zweiter Patient im selben Satz, ASR-Rauschen.
  - Fallen: dramatisch aber grün (offene Fraktur, läuft), unauffällig aber rot (ruhig, drückt die Hand nicht).
  - Minimalpaare: ein Feld kippen, das Label muss mitkippen.
  - Größe: 500 Fälle, davon mindestens 150 Rot und 50 Schwarz. Split 250 Dev, 250 Test. Test eingefroren, einmal am Ende.
  - Sprachen: derselbe Fall parallel in DE, EN, TR, AR, UK. Damit ist der Sprachvergleich gepaart.
- **Orakel-Zerlegung:** drei Läufe pro Methode.
  (a) perfekte Extraktion plus echte Fragepolitik. (b) echte Extraktion plus Volltext. (c) alles echt.
  Die Differenzen zeigen, ob Extraktion, Politik oder Simulator schuld ist.
- **Leakage-Schutz:** Trainingsdaten (Idee 11) von anderem Generator-Prompt und anderen Seeds, Near-Duplicate-Filter (5-Gramm-Überlappung),
  Syn-STARTS und TRIAGE bleiben unangetastete Fremdtests. Der Simulator sieht nie das Label.
- **Kosten/Risiko:** 1–1,5 h, wenige Dollar Opus. Risiko: Opus-Stil ist zu sauber. Gegenmittel: 30 Fälle selbst einsprechen oder schreiben.

### 2. ★ Logischer Abschluss und Rot-Kurzschluss in `bewerte`
- **Hypothese:** Ein großer Teil der 4–6 Rückfragen ist logisch überflüssig. Jede Frage ist eine weitere Chance für einen Extraktionsfehler.
- **Umsetzung:**
  - Implikationen: AF>0 ⇒ atmet. atmet=false ⇒ nicht gehfähig. Radialispuls tastbar oder befolgt=true ändern nichts an atmet.
  - Entscheiden, sobald alle noch möglichen Fälle dieselbe Kategorie haben (ist da, greift aber erst nach den Implikationen).
  - Rot-Kurzschluss als Variante: Rot-Zeichen (Blutung, AF>30, kein Puls bei Atmung, befolgt nicht bei Atmung) ⇒ sofort Rot,
    ohne „gehfähig?“ zu fragen. Bewusste konservative Abweichung vom Baum, getrennt ausweisen.
- **Effekt:** Rot-Fälle mit 0–1 statt 3 Fragen, weniger verpasste Rote. Preis: etwas Übertriage bei gehfähigen Patienten mit Rot-Zeichen.
- **Kosten/Risiko:** 1 h Code, keine GPU. Auf Orakel-Extraktion sofort exakt auswertbar.

### 3. ★ Optimale Fragepolitik als Tabelle, plus Sammelfrage und Stoppregel
- **Hypothese:** „Erster offener Punkt des gewählten Falls“ ist weit vom Optimum. Die Wahl des Zielfalls durchs Modell bringt zusätzlich Varianz.
- **Umsetzung:**
  - Zustandsraum ist winzig (5 Bool-Punkte je 3 Werte, AF in 3 Klassen). Per dynamischer Programmierung die Politik berechnen,
    die die erwartete Fragenzahl minimiert, mit Prioren aus Dialog-500-Dev. Ergebnis als JSON-Lookup, deterministisch auf dem Handy.
  - Kostenasymmetrie: Fragen, die Rot ausschließen könnten, zuletzt. Fragen, die Rot bestätigen könnten, zuerst.
  - Sammelfrage als erste Rückfrage statt Einzelfragen: „Noch kurz: Atmung pro Minute, Puls am Handgelenk, drückt er die Hand?“
    Danach Einzelfragen nur für den Rest. Am Bildschirm die offenen Punkte als antippbare Chips zeigen.
  - Stoppregel: höchstens K Fragen (K=2, 3, 4 testen). Danach „unbekannt“ konservativ werten und die Kategorie als vorläufig markieren.
    Kurve Untertriage und Übertriage über K zeichnen.
- **Effekt:** Median 1–2 statt 4–6 Rückfragen. Deutlich weniger offene Fälle am Rundenlimit.
- **Kosten/Risiko:** 2 h. Risiko: Sammelfrage überfordert das Modell bei der Zuordnung. Darum zusammen mit Idee 4 testen.

### 4. ★ Fragekontext und deterministischer Antwort-Parser
- **Hypothese:** Nach einer geschlossenen Frage braucht es kein 4-GB-Modell, um „ja“, „nein“ oder „36“ zu lesen.
- **Umsetzung:**
  - `_gefragt` und Fragetext in die User-Nachricht aufnehmen.
  - Vorstufe in Code: mehrsprachige Ja/Nein-Lexika und Zahlparser (inklusive Zahlwörter). Trifft sie eindeutig, kein Modellaufruf.
    Sonst Modell mit Enum `{ja, nein, unklar, andere_info}`.
  - Enthält die Antwort mehr als die Antwort („nein, aber er blutet stark am Bein“), läuft der Rest durch die normale Extraktion.
  - Simulator dazu passend: Persona „knapp“ antwortet ohne Feldnamen.
- **Effekt:** Weniger verworfene Zitate, weniger Nachhaken, Antwortzeit pro Runde nahe null.
- **Kosten/Risiko:** 1,5 h. Risiko: „ja“ auf negierte Fragen. Fragen daher nie verneint formulieren.

### 5. ★ Feldweise Extraktion statt Fallwahl
- **Hypothese:** Fallwahl plus 6 Belege in einem JSON koppelt Fehler. Das Modell füllt Lücken passend zum gewählten Fall („nicht gesagt“ wird „normal“).
  Das erklärt gelb↔grün und rot→gelb.
- **Umsetzung, drei Varianten gegen die Baseline:**
  - (a) `fall` aus dem Schema streichen oder hinter `belege` stellen. `wortlaut` bei Texteingabe streichen.
  - (b) Sechs Mikro-Prompts mit gemeinsamem Präfix (KV-Cache), Ausgabe nur `{ja, nein, nicht_gesagt}` bzw. Zahl plus Zitat.
  - (c) Wie (b), dazu Logprobs der Enum-Tokens als Konfidenz. Geht das in LiteRT-LM nicht: drei Prompt-Paraphrasen, Uneinigkeit ⇒ nachfragen.
  - Few-Shots gezielt für die Kippstellen: „sitzt am Bordstein“ ist kein Beleg für gehfähig. AF 30 gegen 31. „reagiert auf Ansprache“ ist nicht „befolgt“.
- **Effekt:** Weniger halluzinierte Normalwerte. Variante (c) liefert die Grundlage für Idee 6.
- **Kosten/Risiko:** 2 h, wenige Dollar Modal. Risiko: sechs Aufrufe sind auf dem Handy langsamer. Mit Präfix-Cache und 1–3 Ausgabetokens vermutlich vertretbar, messen.

### 6. ★ Asymmetrische Absicherung: nur Herabstufungen kosten etwas
- **Hypothese:** Untertriage entsteht fast nur durch falsch „beruhigende“ Werte (Puls da, befolgt, AF ≤30, gehfähig, keine Blutung).
- **Umsetzung:**
  - Jeder Punkt hat eine beruhigende und eine alarmierende Richtung. Alarmierende Werte gelten mit einem Zitat.
  - Beruhigende Werte brauchen hohe Konfidenz (Idee 5c) oder einen Polaritäts-Check: zweiter Mikro-Prompt
    „Sagt das Zitat, dass der Puls tastbar ist? ja/nein“. Sonst gilt der Punkt als offen.
  - Rücklesen vor jedem endgültigen Gelb oder Grün: „Geht nicht, AF 24, Puls da, drückt die Hand: Gelb. Stimmt das?“ Rot wird nie rückgelesen.
  - Rot-Lexikon als Veto: mehrsprachige Wortliste („spritzt“, „bewusstlos“, „schnappt nach Luft“, „kein Puls“).
    Trifft sie und das Ergebnis ist Gelb oder Grün, folgt eine gezielte Bestätigungsfrage.
- **Effekt:** Untertriage Richtung niedriger einstelliger Bereich, Preis ist höchstens eine Zusatzrunde bei Nicht-Roten.
- **Kosten/Risiko:** 2 h. Risiko: Übertriage und Fragenzahl steigen. Darum als Pareto-Kurve berichten, nicht als Einzelzahl.

### 7. Ensemble „schwerste Kategorie gewinnt“ aus vorhandenen Läufen
- **Hypothese:** fallwahl, extract_checked und frei machen unterschiedliche Fehler. Max-Schwere senkt Untertriage sofort.
- **Umsetzung:** Vorhandene Ergebnisdateien pro Fall verbinden. Regel A: schwerste Kategorie. Regel B: Uneinigkeit ⇒ Rückfrage. Ohne neue Inferenz auswertbar.
- **Effekt:** Obergrenze dafür, was Self-Consistency bringen kann, bevor man sie baut.
- **Kosten/Risiko:** 30 min, 0 $. Auf dem Handy doppelte Latenz, daher eher Diagnose als Produkt.

### 8. Arbeitssprache, gepaart getestet
- **Hypothese:** Instruktionen auf Englisch mit Zitaten in Originalsprache schlagen rein deutsche Prompts. Vorab-Übersetzung schadet, weil die Zitatprüfung dann zirkulär wird.
- **Umsetzung:** Dieselben Fälle aus Idee 1 in fünf Sprachen. Drei Bedingungen: Prompt DE, Prompt EN, erst übersetzen dann extrahieren. Rückfragen kommen aus einer übersetzten Fragetabelle, nicht frei generiert.
- **Effekt:** Klare Entscheidung für eine Prompt-Sprache. Feste Fragetabellen pro Sprache senken das Risiko falsch formulierter Rückfragen.
- **Kosten/Risiko:** 1 h, etwa 5 $. Risiko: Opus-Übersetzungen medizinischer Umgangssprache in AR und UK sind ungeprüft.

### 9. Modell-Bake-off in Handy-Quantisierung
- **Hypothese:** Ein allgemeines 4B-Modell mit sauberem JSON kann MedGemma bei reiner Extraktion schlagen. Medizinwissen wird hier kaum gebraucht.
- **Umsetzung:** 4–5 Kandidaten unter 5 GB durch dieselbe Harness (Kandidatenliste vorher auf Verfügbarkeit prüfen, z. B. Gemma-3n-E4B-Basis, Gemma 3 4B, Qwen 4B, Phi-mini).
  Erst vLLM in voller Präzision, dann die besten zwei in 4-Bit (MLX oder GGUF), denn nur das zählt.
- **Effekt:** Entweder Modellwechsel oder Gewissheit, dass MedGemma bleibt. Nebenbei: wie viel kostet die Quantisierung?
- **Kosten/Risiko:** 1,5 h, 10–15 $. Risiko: Textmodelle haben kein Audio. Dann braucht es ein eigenes ASR davor (siehe Idee 12).

### 10. Export-Rauchtest vor jedem Finetuning
- **Hypothese:** Die Kette LoRA → zusammenführen → LiteRT-LM-Konvertierung ist das größte Einzelrisiko der Nacht.
- **Umsetzung:** Dummy-LoRA (100 Schritte) trainieren, mergen, konvertieren, auf dem Gerät oder im Desktop-Runtime laden, fünf Fälle vergleichen. Parallel den MLX-Weg prüfen.
- **Effekt:** Go oder No-Go für Idee 11 nach 45 Minuten statt nach 6 Stunden.
- **Kosten/Risiko:** 45 min. Scheitert es, fließt die Zeit in die Ideen 2–6.

### 11. LoRA nur für Extraktion, nicht für die Entscheidung
- **Hypothese:** Ein auf Feldextraktion trainiertes Modell generalisiert besser als eines, das Kategorien lernt. Der Baum bleibt austauschbar.
- **Umsetzung:**
  - Daten: 6–10k Beispiele aus strukturierter Ground Truth wie Idee 1, aber anderer Generator-Prompt und andere Seeds.
    Eingabe: Äußerung plus gestellte Frage. Ausgabe: Felder mit Zitat.
  - Mischung: 40 % erste Sätze, 40 % kurze Dialogantworten, 20 % harte Negative (nichts Relevantes gesagt ⇒ alles null). Fünf Sprachen. TriageEdge nur als Stilquelle.
  - Training: Rang 16, 2 Epochen, auf den 3090/4090. Frühstopp auf Dev-Rot-Verpasst, nicht auf Loss.
  - Overfitting-Schutz: Auswertung auf Syn-STARTS und Test 50 DE (fremde Verteilung). Fällt dort die Leistung, verwerfen.
  - Vergleich immer in 4-Bit gegen dasselbe Basismodell mit bestem Prompt.
- **Effekt:** Weniger halluzinierte Felder, stabileres JSON, kürzerer Prompt und damit schneller.
- **Kosten/Risiko:** 3–4 h Cluster, etwa 10 $ Opus. Risiko: Modell lernt Opus-Stil statt Sanitätersprache. Der Gewinn kann nach Quantisierung verschwinden.

### 12. Getrenntes ASR vor dem Sprachmodell
- **Hypothese:** Ein unabhängiges Transkript macht die Zitatprüfung erst echt und erlaubt Textmodelle.
- **Umsetzung:** 100 Fälle per TTS vertonen, Sirenen- und Windrauschen bei 10 und 0 dB mischen. Vergleich: Audio direkt ins Modell gegen Whisper-Klasse-ASR plus Text.
  Messen: Zahlentreue (AF), Negationen, Endergebnis.
- **Effekt:** Entscheidung über die Pipeline. Zahlenfehler bei AF 30 gegen 13 sind klinisch die gefährlichsten.
- **Kosten/Risiko:** 2 h, 5–10 $. TTS ist sauberer als echte Einsatzsprache. Zweites Modell kostet RAM.

### 13. Fehlerkatalog durch Opus aus den vorhandenen Logs
- **Hypothese:** Die Fehler bündeln sich in fünf bis sechs Klassen. Ohne Zählung optimiert man an der falschen Stelle.
- **Umsetzung:** Alle falschen Dialoge der bisherigen Läufe an Opus mit festem Raster: Extraktion falsch (welches Feld, welche Richtung),
  Zitat verworfen, Frage überflüssig, Antwort nicht zugeordnet, Limit erreicht, Simulator antwortet falsch, Label fraglich.
- **Effekt:** Priorisierung der Ideen 2–6 mit Zahlen. Findet auch fehlerhafte Labels in Test 50 DE.
- **Kosten/Risiko:** 30 min, 2–3 $. Als Erstes laufen lassen.

### 14. mSTaRT-Abgleich der Falltabelle
- **Hypothese:** Ein Teil der gelb↔grün-Fehler ist ein Definitionsproblem (Befund 7), kein Modellproblem.
- **Umsetzung:** `faelle.json` gegen die offizielle Vorlage und gegen die Label-Logik der Datensätze legen. Pro Datensatz notieren, welcher Baum die Labels erzeugt hat.
- **Effekt:** Verhindert, dass man gegen inkonsistente Labels optimiert.
- **Kosten/Risiko:** 30 min. Kein Risiko.

## Reihenfolge für 10 Stunden

| Zeit | Parallel A (Code, CPU) | Parallel B (GPU, Modal) |
|---|---|---|
| 0–1 h | 13 Fehlerkatalog, 7 Ensemble, 14 Abgleich | 10 Export-Rauchtest |
| 1–2,5 h | 1 Benchmark bauen | Baselines auf Dialog-500-Dev |
| 2,5–5 h | 2, 3, 4 Dialogkern | 9 Bake-off, 11 LoRA-Training starten (falls 10 grün) |
| 5–8 h | 5, 6 Extraktion und Absicherung | 8 Sprache, 12 ASR |
| 8–10 h | Bestes System einfrieren, Test einmal, Statistik | LoRA in 4-Bit gegenprüfen |

## Belastbarer Nachweis

- **n=50 reicht nicht.** Bei 80 % ist das 95-%-Intervall etwa ±11 Punkte. 8 % Untertriage sind 4 Fälle.
- **Primärmetrik vorab festlegen:** Anteil verpasster Roter im Dialogmodus. Sekundär: kritische Untertriage, Genauigkeit, Rückfragen pro Fall, Anteil offener Fälle.
- **Gepaart testen:** gleiche Fälle, gleicher Simulator-Seed. McNemar für Genauigkeit, gepaarter Bootstrap (10 000 Züge) für Untertriage und Fragenzahl.
- **Null verpasste Rote heißt nicht null:** Bei 0 von 150 liegt die obere 95-%-Grenze bei etwa 2 % (Dreierregel). Deshalb mindestens 150 Rote im Test.
- **Simulator-Varianz:** Jeder Lauf mit 3 Simulator-Seeds. Streuung zwischen Seeds berichten. Ist sie größer als der Effekt, gilt der Effekt nicht.
- **Dev und Test trennen:** Alle Entscheidungen auf Dev. Test genau einmal. Dazu die Fremdtests (Syn-STARTS, TRIAGE, Test 50 DE) unverändert.
- **Immer als Pareto berichten:** Untertriage gegen Übertriage gegen Fragenzahl. „Alles Rot“ hat 0 % Untertriage und darf nicht gewinnen.
- **Bei 10+ Vergleichen:** Holm-Korrektur oder klar zwischen bestätigend (eine Hypothese) und explorativ (Rest) trennen.

## Fallstricke

- Der Orakel-Simulator antwortet mit Feldnamen. Das schönt fallwahl gegenüber frei.
- Ein LLM-Sanitäter mit Volltext kann das Label verraten oder ungefragt alles nachliefern. Persona und Antwortlänge begrenzen, Leck-Regex laufen lassen.
- vLLM in voller Präzision ist nicht das Handy. Endergebnisse nur in 4-Bit zählen.
- Erzwungenes JSON-Schema verhält sich je Runtime anders. Auf dem Zielruntime gegenprüfen.
- Synthetische Daten vom selben Generator in Training und Test ergeben Scheingewinne.
- Rot-Kurzschluss und Stoppregel weichen vom Algorithmus ab. Fachlich freigeben lassen und getrennt ausweisen.
- Temperatur 0 ist auf verschiedenen Backends nicht bitgleich. Kleine Differenzen nicht überinterpretieren.
