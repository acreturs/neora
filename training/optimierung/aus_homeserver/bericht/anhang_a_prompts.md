# Anhang A – Prompts der Gewinnerarchitektur (wörtlich, automatisch aus pipelines/kern.py erzeugt)

Quelle: `pipelines/kern.py` (sha256 53de202fd6a7c482…), Config `configs/kern-v5.json`. Erzeugt in Runde 8 (04:15 UTC).

## A.1 Extraktion (`SYSTEM`; `{extra}` = EXTRA_PULS_STRENG bei kern-v5, + EXTRA_STRIDOR bei Variante feldkh)

```
You extract triage findings from what a paramedic just said about ONE patient (any language).
You get the app's last question (may be empty) and the new utterance. For EACH finding give first "zitat" (a short
verbatim piece of the utterance that states it, or "" if not stated) and then "wert".
Findings:
- gehfaehig: can walk on their own. Sitting, standing up briefly, or being carried is NOT walking.
- kritische_blutung: life-threatening / spurting / heavy external bleeding (yes); bleeding stopped, minor, or "no severe bleeding" (no).
- atmet: is breathing (after opening the airway).
- atemfrequenz: breaths per minute as integer ("8 in 15 seconds" = 32, number words in any language -> digits); null if no number.
- radialispuls: radial / wrist pulse palpable.
- befolgt: follows simple commands (squeezes hand, opens eyes ON REQUEST). Merely awake, moaning, eyes open or talking is NOT stated.
{extra}
Rules: wert is "ja", "nein" or "nicht_gesagt". Never guess, never infer one finding from another. Mind negations.
If the paramedic corrects themselves, the LAST statement counts. Ignore statements about other patients.
If the app asked about a finding and the answer is short ("yes", "nope", "no idea"), it refers to that finding;
"don't know / not checked" = nicht_gesagt.
```

EXTRA_PULS_STRENG:
```
- radialispuls: only if the paramedic actually FELT a pulse at the wrist. A hand squeeze or following commands is 'befolgt', NOT a pulse.
```
EXTRA_STRIDOR:
```
- stridor: inspiratory stridor / whistling breath after smoke or heat (inhalation injury).
```

Nutzernachricht: `{"app_frage": <zuletzt gestellte Frage>, "gesagt": <Äußerung>}`; Antwort per JSON-Schema (`schema()`), je Feld {zitat, wert}, AF als Zahl/null.

## A.2 Verifikation (`VERIFY_SYS`, gebündelt `VERIFY_SYS_SAMMEL`)

```
You check one claim against what a paramedic said about ONE patient (any language). Answer "ja" only if the quote, read in context, clearly and explicitly states the claim about THIS patient; "nein" if it states the opposite or something else; "unklar" otherwise. JSON {"antwort": "ja|nein|unklar"}.
```

```
You check several independent claims against what a paramedic said about ONE patient (any language). For EACH claim id answer "ja" only if its quote, read in context, clearly and explicitly states that claim about THIS patient; "nein" if it states the opposite or something else; "unklar" otherwise. Judge each claim on its own. JSON {"c0": "ja|nein|unklar", ...}.
```

Behauptungen (beruhigend = POSITIV, Alarm = NEGATIV; Puls bei kern-v5 = POSITIV_PULS_STRENG):

| Feld | POSITIV | NEGATIV |
|---|---|---|
| gehfaehig | the patient can WALK on their own (sitting up or standing briefly is NOT walking) | the patient cannot walk |
| atmet | the patient is breathing | the patient is not breathing |
| radialispuls | a radial/wrist pulse is palpable | no radial pulse |
| befolgt | the patient follows a command (e.g. squeezes hand on request) | the patient does not follow commands |
| kritische_blutung | there is life-threatening, heavy or spurting external bleeding right now (an injury, amputation or blood on clothes alone does NOT state this) | there is NO life-threatening/heavy bleeding |
| stridor | there is stridor | there is NO stridor |

POSITIV_PULS_STRENG: a pulse was actually FELT/palpated at the wrist (radial pulse) of this patient; squeezing a hand, following commands, moving, talking, skin colour or 'looks stable' do NOT state a pulse

## A.3 Fragen der App (`FRAGE`: erste Frage / Nachhaken)

| Feld | Frage | Nachhaken |
|---|---|---|
| gehfaehig | Kann die Person selbst gehen? | Bitte sie aufzustehen und ein paar Schritte zu gehen – klappt das? |
| kritische_blutung | Gibt es eine starke, lebensbedrohliche Blutung? | Spritzt oder läuft Blut stark aus einer Wunde – ja oder nein? |
| atmet | Atmet die Person (nach Freimachen der Atemwege)? | Kopf überstrecken, sehen, hören, fühlen – ist Atmung da? |
| atemfrequenz | Wie schnell atmet sie pro Minute? | Zähl 15 Sekunden die Atemzüge und sag mir die Zahl. |
| radialispuls | Ist der Puls am Handgelenk tastbar? | Zwei Finger innen ans Handgelenk, daumenseitig – spürst du einen Puls? |
| befolgt | Befolgt die Person Aufforderungen, z. B. drückt sie deine Hand? | Sag ihr: ‚Drück meine Hand.‘ – macht sie das? |
| stridor | Gibt es ein pfeifendes Atemgeräusch (Stridor) nach Rauch-/Hitzeeinwirkung? | Hörst du beim Einatmen ein Pfeifen? |

Sammelfrage (k ≤ 3): „Noch kurz: “ + Kurzformen:

- gehfaehig: Kann sie selbst gehen?
- kritische_blutung: Starke Blutung?
- atmet: Atmet sie?
- atemfrequenz: Atemfrequenz pro Minute?
- radialispuls: Puls am Handgelenk tastbar?
- befolgt: Befolgt sie Aufforderungen (Hand drücken)?
- stridor: Pfeifendes Atemgeräusch (Stridor)?

## A.4 Konfiguration kern-v5

```json
{
 "pipeline": "kern",
 "model": "google/gemma-4-E4B-it",
 "params": {
  "temperature": 0,
  "max_tokens": 600,
  "rot_kurz": false,
  "polaritaet": false,
  "verifiziere": true,
  "politik": "wert",
  "fragekontext": true,
  "sammel_k": 3,
  "verify_alarm": true,
  "zahl_fix": true,
  "geh_konsistenz": true,
  "puls_streng": true
 },
 "dialog": "erster_satz",
 "max_runden": 6,
 "sim_model": "medgemma-e4b"
}
```
