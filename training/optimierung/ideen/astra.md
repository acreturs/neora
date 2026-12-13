# Meine Empfehlung für die Nacht

**Ich würde das Sprachmodell zu einem spezialisierten Übersetzer zwischen gesprochener Sprache und einem kleinen, ausführbaren Befundformat machen.** Die eigentliche Innovation liegt darin, dass der Code erkennen kann, welche mögliche Fehlinterpretation eine Entscheidung gefährlich machen würde, und genau diese gezielt überprüft.

Vorher gibt es allerdings drei überraschende Befunde. Ich habe dafür die vorhandenen Python-Implementierungen und Entwicklungsdaten lokal untersucht.

## 1. Was ich bereits nachweisen konnte

### TriageEdge hat ein viel größeres Leakage-Problem als angenommen

Ich habe aus `te-train` ein Wörterbuch aus **32 Beschwerdeformulierungen** und den zugehörigen Farben gebaut. Anschließend habe ich auf `te-dev` ausschließlich nach diesen Formulierungen gesucht. Keine medizinischen Regeln, kein Sprachmodell, keine Vitalparameter.

| Eingabe | Richtige Zuordnung | Falsch | Unbekannt |
|---|---:|---:|---:|
| Volltext | **322/322** | 0 | 0 |
| Erster Satz | **263/322** | 0 | 59 |

Die vorhandenen `familie`-IDs von Train und Dev überschneiden sich dabei tatsächlich nicht.

Beispielsweise bedeutet `painful ankle dislocation` in diesen Daten zuverlässig Gelb. Das kann ein kleines Modell problemlos auswendig lernen.

**Konsequenz:** TriageEdge eignet sich zum Training sprachlicher Muster und für Regressionstests. Ein Spitzenwert darauf ist kein überzeugender Nachweis funktionierender Triage. Der entscheidende Benchmark muss diese Korrelation absichtlich zerstören.

### Eure Falltabelle verpasst selbst mit perfekten Befunden 22,7 % der Roten

Ich habe die strukturierten Befunde direkt aus den englischen Vorlagen gelesen und damit `fallwahl.bewerte()` ausgeführt.

| Regelvariante, jeweils kumulativ | Verpasste Rote Train | Verpasste Rote Dev |
|---|---:|---:|
| Aktuelle Falltabelle | 146/494 | 30/132 |
| + Keine Atmung → Rot gemäß TriageEdge | 128 | 30 |
| + AF < 10 | 44 | 2 |
| + inspiratorischer Stridor | **0** | **0** |

Das sind gemessene Ergebnisse eines reinen Regeltests. Die zusätzlichen Regeln erklären sämtliche Abweichungen auf diesen Entwicklungsdaten.

Für eure Münchner Anwendung ist außerdem die [offizielle Vorsichtungsempfehlung Bayern 2025, S. 17](https://rda.aelrd-bayern.de/ords/apexext/f?p=405%3A21%3A%3AAPPLICATION_PROCESS%3DGETFILE_EMPF%3A%3A%3AFILE_ID%3A273#page=17) besonders relevant. Sie enthält unter anderem Inhalationstrauma mit Stridor, erforderliches Offenhalten der Atemwege, Rekapillarisierung und altersabhängige Atemfrequenzgrenzen. Sie unterscheidet sich von der [ärztlichen mSTaRT-Checkliste](https://disaster-medicine.com/wp-content/uploads/2025/07/mSTaRT-2025.pdf).

### Zwei bislang übersehene Implementierungsfehler

**Dialoggedächtnis.** `harness.py:133` gibt bei `regex`, `extract` und `extract_checked` die bisherigen Werte unter `felder` zurück. `dialog.py:48` liest ausschließlich `state`.

In acht konstruierten Dialogen mit dem echten Regex-Parser und strukturierten Antworten ergab sich:

| | Unverändert | Mit `state=fields` |
|---|---:|---:|
| Endgültig entschieden | 0/8 | 8/8 |
| Gemeldete Genauigkeit | 87,5 % | 100 % |

Die 87,5 % entstehen durch das vorläufige Rot. Das sind gezielte Funktionstests, keine repräsentative Genauigkeitsschätzung.

**Zahlenprüfung.** Ich habe ausprobiert, welche AF-Werte `pruefe_belege()` bei identischem Originalzitat akzeptiert.

| Tatsächliches Zitat | Akzeptierte AF-Werte |
|---|---|
| „Sechs Atemzüge in 15 Sekunden“ | 6, 15, 23, 24, 25 |
| „AF 31, Puls 80“ | 22, 23, 24, 31, 80 |
| „Atmung schnell“ | **sämtliche Werte von 1 bis 80** |

Zusätzlich akzeptiert der unscharfe Textvergleich in 40 von 40 konstruierten Beispielen das verfälschte Zitat „AF 30, Puls X“, obwohl tatsächlich „AF 31, Puls X“ gesagt wurde.

Die gleiche problematische Zahlenlogik steht im Swift-Port `Belegpruefung.swift`.

**Diese Fehler würde ich vor dem ersten kostenpflichtigen Experiment beheben.**

---

## 2. Elf neue Experimente, priorisiert

Die Zeitangaben beziehen sich auf einen ersten aussagekräftigen Versuch. Laufzeiten und erwartete Verbesserungen sind Schätzungen.

### 1. Den Benchmark gegen Auswendiglernen immunisieren ★

**Idee:** Dieselbe Geschichte muss mehrere unterschiedliche korrekte Kategorien haben können.

**Umsetzung · 1 h:** Je 50 neutrale Einstiegssätze mit vier plausiblen Fortsetzungen kombinieren. Dieselbe Verletzungsbeschreibung, dieselbe Person, unterschiedliche entscheidende Befunde. Zusätzlich dieselben Befunde mit unterschiedlich dramatischen Geschichten kombinieren. Alle Geschwister bleiben im selben Split. Opus kontrolliert die sprachliche Plausibilität.

**Messung:** Anteil der Vierergruppen, in denen alle Entscheidungen stimmen. Farbwechsel bei veränderter Geschichte und konstanten Befunden müssen ausbleiben.

**Risiko:** Unplausible Kombinationen. Deshalb nur medizinisch kompatible Varianten verwenden.

### 2. Das Modell darf keine einzige Zahl erzeugen ★

**Idee:** Zahlen werden zu Referenzen auf Eingabestellen.

**Umsetzung · 1,5 h:** Der Code annotiert das Transkript vor der Modellanfrage.

```text
Patient [A:56] Jahre, Puls [B:80],
[C:8] Atemzüge in [D:15] Sekunden.
```

Das Modell liefert lediglich:

```json
{"af_count":"C","af_seconds":"D","pulse_rate":"B"}
```

Der Code berechnet die Frequenz. Bei direkter Frequenzangabe gibt es `af_per_minute`. Für fehlende Zahlen ausschließlich `null`.

Damit verschwinden erfundene Zahlen, Rundungstoleranzen und ein Teil der Zahlendreher konstruktiv.

**Messung:** 200 Beispiele mit mehreren Zahlen, Einheiten und Korrekturen. Falsche Zuordnung sowie Überschreitung einer Entscheidungsgrenze messen.

**Risiko:** Das Modell kann weiterhin die falsche Referenz auswählen. Deshalb zusätzlich Einheit und unmittelbaren sprachlichen Kontext prüfen.

### 3. Gegenbeispiele zur eigenen Entscheidung suchen ★

**Idee:** Der Code versucht, jede geplante Entscheidung mit genau einem plausiblen Erkennungsfehler zu widerlegen.

**Umsetzung · 1,5 h:** Für jeden unsicheren Befund alternative Interpretationen erzeugen. Negation verloren, Zahl falsch zugeordnet, anderer Patient, veralteter Befund. Den Regelbaum auf jeder Alternative erneut ausführen.

```text
Aktuelles Ergebnis             Gelb
Ohne Befund „Puls tastbar“     Gelb oder Rot
Ohne Befund „AF 24“           Gelb oder Rot
Ohne Altersangabe              Gelb
```

Nur entscheidungsrelevante, tatsächlich zweifelhafte Angaben benötigen eine Klärung. Bei mehreren Unsicherheiten auch gemeinsame Varianten prüfen.

**Messung:** Wie viele absichtlich injizierte gefährliche Einzelfehler werden vor Abschluss entdeckt? Wie viele zusätzliche Fragen entstehen?

**Risiko:** Eine unvollständige Liste möglicher Erkennungsfehler erzeugt falsches Vertrauen.

### 4. Opus soll die Fehler des kleinen Modells trainieren ★

**Idee:** Die Trainingsdaten entstehen adaptiv anhand der tatsächlichen Schwächen des Schülermodells.

**Umsetzung · 2 h für den ersten Zyklus:**

1. 500 Dialogzüge aus `te-train` erzeugen.
2. Kleines Modell extrahieren lassen.
3. Fehler nach ihrer Auswirkung auf die Regelentscheidung sortieren.
4. Opus erzeugt pro gefährlichem Fehler acht sprachlich unterschiedliche Varianten.
5. Die korrigierten Befundänderungen fließen ins nächste Training ein.

Auch richtige Endfarben mit falschen Zwischenbefunden als Trainingsfehler behandeln.

**Messung:** Bei identischer Anzahl Trainingstokens gegen zufällig generierte Trainingsdaten vergleichen.

**Risiko:** Das Training konzentriert sich zu stark auf wenige Fehlertypen. 40 % des Trainings zufällig und breit gestreut lassen.

### 5. Fragen als akustisch robuste Übertragung gestalten

**Idee:** Bereits die Formulierung der Frage beeinflusst, wie gefährlich ein Spracherkennungsfehler werden kann.

„Tastbar“ und „nicht tastbar“ unterscheiden sich durch ein einziges leicht verlorenes Wort.

**Umsetzung · 1 h:** Kurze Antwortmöglichkeiten mit möglichst unterschiedlichen Lautfolgen anbieten.

> „Puls am Handgelenk? Spürbar, fehlt oder ungeprüft?“

Je Sprache mehrere Formulierungen erstellen. Mit TTS und abgeschnittenen ersten 100–300 ms testen. Freie Antworten bleiben erlaubt.

**Messung:** Anteil gefährlicher Polaritätswechsel je Formulierung und Sprache.

**Risiko:** Aufgezählte Optionen können Antworten beeinflussen. Gegen offene Fragen mit echten Sprechern prüfen.

### 6. Eine Rückfrage darf die Bedeutung eines Messwerts klären

**Idee:** Die wertvollste Frage betrifft manchmal die Einheit oder Herkunft eines bereits genannten Werts.

**Umsetzung · 45 min:** Neben medizinischen Feldern offene Interpretationsfragen speichern.

> „Sechs gezählt.“

Mögliche Interpretationen sind eine Frequenzangabe oder eine Zählung über einen bestimmten Zeitraum. Die App fragt:

> „Auf welchen Zeitraum beziehen sich die sechs Atemzüge?“

Besonders wichtig, weil eure aktuelle Nachhakfrage in `faelle.json` von einer Minutenfrequenz auf eine 15-Sekunden-Zählung wechselt.

**Messung:** Korrekte Verarbeitung verkürzter Antworten und Zahl notwendiger Rückfragen.

**Risiko:** Der Zeitraum muss zuverlässig im Dialogzustand erhalten bleiben.

### 7. Einen kleinen Befehlswortschatz anstelle riesiger JSON-Antworten trainieren

**Idee:** Das Modell erzeugt nur Änderungen am bisherigen Zustand.

**Umsetzung · 1,5 h:** Ein kompaktes Ausgabealphabet definieren.

```text
W-@1 B+@2 F=C/D P-@4
```

`W-` bedeutet nicht gehfähig, `B+` vorhandene Atmung, `P-` fehlender Radialispuls. `@` verweist auf nummerierte Textsegmente. Weitere Operationen für Korrektur, unbekannt und Patientenwechsel.

Das Modell muss weder die gesamte Falltabelle noch alte Befunde erneut ausgeben. Ein strikter Parser verwirft ungültige Operationen.

**Messung:** Befundgenauigkeit, Ausgabetokens, ungültige Antworten und Wall-Clock-Latenz gegen das bisherige JSON.

**Risiko:** Kleine Modelle verstehen künstliche Kürzel anfangs schlecht. Deshalb zuerst lesbare Kurzschlüssel, anschließend LoRA.

### 8. Das Modell lernt explizit, wann es schweigen muss

**Idee:** Eine Behauptung verschwindet gezielt aus dem Text. Genau dann muss der entsprechende Modellausgang ebenfalls verschwinden.

**Umsetzung · 1 h:** Für jeden Trainingsdialog automatisch Varianten erzeugen:

- Original.
- Entscheidenden Beleg gelöscht.
- Beleg einer anderen Person zugeordnet.
- Beleg als vergangene Beobachtung markiert.
- Beleg durch eine Frage ersetzt.

Beispielsweise darf „Hat jemand den Puls geprüft?“ keinen Pulsbefund erzeugen.

**Messung:** Anteil erfundener Befunde bei entfernten Belegen sowie Erhalt aller übrigen korrekten Befunde.

**Risiko:** Zu viele negative Beispiele führen zu übermäßiger Enthaltung.

### 9. Audio zweimal unabhängig lesen, aber nur einmal vollständig generieren

**Idee:** Ein kleines ASR-Modell liefert das Transkript. Das multimodale Gemma prüft ausschließlich akustisch zweifelhafte, entscheidungsrelevante Ausschnitte.

**Umsetzung · 2 h:** Wortzeitstempel verwenden, um beispielsweise die relevanten zwei Sekunden vor und nach einer Pulsangabe auszuschneiden. Gemma bekommt nur dieses Audio und eine offene Extraktionsfrage ohne vorgegebene ASR-Antwort. Bei Abweichung Rückfrage.

Wichtig für heute Nacht: `lauf.py:72–76` nimmt `audio_b64` entgegen und verwirft es aktuell. Das Modal-Backend unterstützt es bereits. Durchreichen und mit zwei inhaltlich verschiedenen Audios testen.

**Messung:** Gefährliche ASR-Fehler, die der zweite Kanal entdeckt, sowie Zusatzlatenz pro Patient.

**Risiko:** Beide Modelle können am gleichen undeutlichen Audio scheitern.

### 10. Explizites Zurücknehmen von Befunden und Patientenwechsel

**Idee:** Eine Korrektur muss alle daraus abgeleiteten Schlussfolgerungen ungültig machen können.

**Umsetzung · 1 h:** Beobachtungen als Ereignisse mit `patient_id`, `turn`, `source`, `supersedes` speichern. Bei Änderungen den Zustand neu berechnen.

> „Der läuft. Moment, das ist der Nachbar. Meiner liegt hier.“

In der iOS-App zusätzlich jede laufende Modellanfrage an Patienten-ID und Sitzungsnummer binden. Verspätete Ergebnisse nach einem Wechsel verwerfen.

**Messung:** 100 Dialoge mit Korrekturen und Patientenwechsel. Anteil übernommener Fremdbefunde und veralteter Entscheidungen.

**Risiko:** Mehrdeutige Personenreferenzen benötigen eine explizite Klärung.

### 11. Die bessere Demo und die bessere Metrik

**Idee:** Zeigt, wie schnell das System unter Zeitdruck korrekt entscheidet und wie es auf widersprüchliche Informationen reagiert.

**Umsetzung · 1 h:** Jeden Dialog nach 0, 1, 2, 3 und weiteren Antworten auswerten. Zusätzlich zufällig unterbrechen. Eine Kurve darstellen, wie viele rote Fälle zu jedem Zeitpunkt korrekt und endgültig erkannt wurden.

Live-Demo im Flugmodus mit drei nahezu identischen Fällen. Die Jury darf einen Befund oder eine Zahl verändern. Die App zeigt sofort, welcher Befund die Entscheidung verändert hat.

**Messung:** Korrekt erkannte Rote nach zwei Antworten, Zeit bis zur belegten Entscheidung, falsche Entwarnungen bei Abbruch.

**Risiko:** Unbegründetes pauschales Rot könnte die Metrik manipulieren. Deshalb ausschließlich belegte, endgültige Entscheidungen zählen und Übertriage daneben anzeigen.

---

## 3. Wie ihr einen echten Vorsprung nachweist

Ich würde vor dem Experiment folgende Bewertung festschreiben:

| Kennzahl | Bedeutung |
|---|---|
| **Rot-Verfehlung** | Rot → Gelb/Grün/Schwarz geteilt durch alle tatsächlich Roten |
| **Rot ohne korrekten Abschluss** | Zusätzlich offene Fälle und technische Fehler |
| Übertriage | Anteil unnötiger Rot-Einstufungen |
| Abdeckung | Anteil endgültig entschiedener Fälle |
| Konsistenz | Vollständig korrekt gelöste kontrafaktische Fallgruppen |
| Effizienz | Median und P95 der Rückfragen und Gesamtdauer |

Die bisherigen 92 % bleiben ein interessanter Volltextvergleich. Gegen den Dialogmodus würde ich sie ausschließlich unter identischen Eingabebedingungen vergleichen.

Weitere notwendige Änderungen am Runner:

- `metrics.py` muss endgültige und vorläufige Ergebnisse getrennt auswerten.
- `lauf.py` entfernt technische Fehler derzeit vor der Auswertung. Diese müssen im Nenner bleiben.
- `dialog.py` darf dem Simulator die Antwort nicht über `naechstes_feld` verraten, wenn die ausgesprochene Frage etwas anderes bedeutet. Alle Kandidaten über denselben Simulator schicken.
- Sechs tatsächlich beantwortbare Rückfragen ermöglichen. Aktuell wird die letzte Antwort teilweise erzeugt und anschließend verworfen.
- `daten.py` momentan nicht erneut ausführen. Der vorhandene Code splittet zeilenweise und würde die Familientrennung überschreiben.

**Statistik:** Auf Dev optimieren, anschließend einen Hauptkandidaten vorab festlegen. Einmaliger Blindtest gegen B0–B4. Gepaarte Differenzen mit 10.000 Bootstrap-Ziehungen über ganze Fallfamilien. McNemar auf unabhängigen Fallpaaren. Fremddatensätze separat ausweisen.

---

# 4. Meine konkrete Zielarchitektur

## Whisper Small + Gemma 4 E2B + deterministische Entscheidungslogik

Das wäre meine Wahl für das iPhone 17 Pro.

| Baustein | Konkrete Wahl |
|---|---|
| Aufnahme | Push-to-talk, 16 kHz Mono, lokaler Audiopuffer |
| Spracherkennung | WhisperKit `openai_whisper-small`, mehrsprachig, Wortzeitstempel |
| Sprachverständnis | `google/gemma-4-E2B-it`, LiteRT-LM, GPU |
| Extraktion | Kompakte Befundänderungen mit Text- und Zahlenreferenzen |
| Gedächtnis | Patientengebundene, korrigierbare Beobachtungen |
| Entscheidung | Versionierter Regelbaum in Swift, identische Referenz in Python |
| Rückfragen | Berechnete Auswahl aus lokalisierten Fragevorlagen |
| Unsicherheit | Gezielte Audioüberprüfung und Klärung entscheidender Befunde |
| Abschluss | Belegter Vorschlag mit menschlicher Bestätigung |

### Warum genau diese Modelle?

[Gemma 4 E2B](https://developers.google.com/edge/litert-lm/models/gemma-4) benötigt im offiziellen LiteRT-LM-Bundle 2,58 GB. Google dokumentiert auf dem iPhone 17 Pro mit GPU rund 56 Ausgabetokens pro Sekunde und 0,3 Sekunden bis zum ersten Token unter Benchmarkbedingungen.

[Whisper Small für WhisperKit](https://huggingface.co/argmaxinc/whisperkit-coreml/tree/main/openai_whisper-small) benötigt 486 MB.

**Zusammen rund 3,07 GB Modellartefakte.** Damit bleibt gegenüber dem bisherigen 4,69-GB-MedGemma-Bundle erheblicher Spielraum. Der tatsächliche Spitzen-RAM muss gemessen werden.

E2B kann außerdem bei Bedarf Audio selbst verarbeiten. Damit habt ihr einen zweiten akustischen Prüfkanal innerhalb des ohnehin geladenen Modells. Die medizinische Klassifikation übernimmt vollständig der Code.

### Ablauf pro Patient

```text
Sprache
   ↓
Whisper Small → Transkript + Sprache + Zeitstempel
   ↓
Zahlen, Einheiten und Textsegmente nummerieren
   ↓
Eindeutige Kurzantwort? ── ja → deterministisch verarbeiten
   ↓ nein
Gemma 4 E2B → ausschließlich neue Befundoperationen
   ↓
Referenzen, Negation, Einheit, Patient, Korrekturen prüfen
   ↓
Regelbaum über alle plausiblen Zustände ausführen
   ↓
Kann ein plausibler Erkennungsfehler das Ergebnis verändern?
   ├─ ja → gezielte Audioüberprüfung oder Rückfrage
   └─ nein → belegter Vorschlag → menschliche Bestätigung
```

### Fragepolitik

Die medizinische Reihenfolge des gewählten Protokolls bleibt verbindlich. Innerhalb der zulässigen Fragen würde ich folgende Nutzenfunktion verwenden:

\[
U(q)=
\frac{
P(\text{verwertbare Antwort}\mid q)
\cdot
\mathbb E[\text{vermiedene Fehlentscheidung}\mid q]
}{
\text{Antwortzeit}+\text{Messaufwand}+\text{Inferenzzeit}
}
\]

Die benötigten Wahrscheinlichkeiten aus Entwicklungsdialogen schätzen. Untertriage bei Rot besonders stark gewichten. Prioritäten und Gewichte auf Dev variieren.

Der wichtige Zusatz gegenüber einer gewöhnlichen Informationsgewinn-Strategie ist, dass auch die **Überprüfung eines bereits bekannten Befunds** eine zulässige Aktion ist.

Bei ungeklärten kritischen Widersprüchen oder erschöpftem Fragenbudget bleibt das Ergebnis offen und verlangt menschliche Prüfung. Schwarz im App-Profil nur entsprechend der festgelegten fachlichen Bestätigungsregel.

### Training

Mein konkreter Pilot für eine 24-GB-GPU:

- **Gemma 4 E2B, LoRA Rang 16**, Alpha 32, Dropout 0,05.
- Lernrate `1e-4`, eine Epoche, effektive Batchgröße 32, Sequenzlänge 512 als Ausgangspunkt.
- Sprachmodell trainieren, Audioencoder unverändert lassen.
- 4.000–6.000 kurze Trainingszüge ausschließlich aus `te-train` und daraus erzeugten Varianten.

| Anteil | Trainingsmaterial |
|---:|---|
| 25 % | Freie, vollständige Befundmeldungen |
| 20 % | Verkürzte Antworten mit Fragekontext |
| 20 % | Fehler des bisherigen Schülermodells |
| 15 % | Gelöschte Belege und notwendige Enthaltung |
| 10 % | Zahlendreher, Einheiten und Mehrdeutigkeiten |
| 10 % | Korrekturen und Patientenwechsel |

Opus formuliert die Äußerungen. Der Generator kennt die strukturierten Sollbefunde. Die Trainingsziele enthalten ausschließlich Befundoperationen.

Adapter anschließend zusammenführen und über den [offiziellen LiteRT-Export für Gemma 4](https://developers.google.com/edge/litert/conversion/pytorch/genai) konvertieren. Die Audiofunktion nach dem Export ausdrücklich prüfen. Den Adapter nur übernehmen, wenn das tatsächlich quantisierte Modell den unveränderten E2B schlägt.

---

# 5. Plan für die Nacht

| Uhrzeit | Aufgabe | Ergebnis |
|---|---|---|
| 22:10–22:40 | Zustandsverlust, Bewertung, Rundenlimit und Audioübergabe reparieren | Vertrauenswürdiger Runner |
| 22:40–23:20 | Regelprofile definieren, Zahlenreferenzen implementieren | Fehlerfreie konstruktive Regeltests |
| 23:20–00:20 | Kontrafaktischen Benchmark erstellen und einfrieren | 200 Dev-, 300 Blindtestfälle |
| 00:20–01:00 | B0–B4, MedGemma und Gemma E2B auf Dev vergleichen | Belastbare Ausgangswerte |
| 01:00–02:00 | Kompakte Extraktion und Gegenbeispielprüfung | Erste neue Gesamtpipeline |
| 02:00–02:45 | Fehler des E2B analysieren, adaptive Trainingsdaten generieren | Trainingssatz |
| 02:45–05:15 | LoRA-Training und Export, parallel Fragepolitik und Audioexperimente | Quantisierter Kandidat |
| 05:15–06:00 | Komponenten einzeln abschalten und ihren Beitrag messen | Nachweis der wirksamen Komponenten |
| 06:00–06:30 | Gewinnerkonfiguration einfrieren und Kosten prüfen | Finale Auswahl |
| 06:30–07:40 | Einmalige Endauswertung, Konfidenzintervalle, Vergleich | Ergebnisbericht |
| 07:40–08:00 | Artefakte sichern, Cluster aufräumen, Demo vorbereiten | Reproduzierbare Übergabe |

**Modal-Budgetplanung:** 15 $ Baselines, 20 $ Extraktion, 10 $ Fragepolitik, 10 $ Audio und Varianten, 30 $ Endauswertung, 10 $ Reserve. Nach jedem 20-Fälle-Pilot die tatsächlichen Kosten hochrechnen. Export-Rauchtest bereits während der ersten Benchmarkgenerierung starten.

**Wenn die Zeit knapp wird, würde ich zuerst Experimente 1, 2, 3, 4 und 7 durchführen.** Dort sehe ich den größten gemeinsamen Hebel für Genauigkeit, Untertriage und Geschwindigkeit.

Meine Architektur ist eine begründete Empfehlung für den Forschungsprototyp. Die lokalen Daten- und Codebefunde habe ich überprüft, die Modellüberlegenheit und iPhone-Laufzeit dieser konkreten Kombination sind noch experimentell zu belegen. Die gesperrten Testsets habe ich unangetastet gelassen.
