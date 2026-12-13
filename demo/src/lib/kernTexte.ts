// Gelockerte Texte für die Methode kern (params.kern_texte), genutzt von Demo und Gold-Datensatz.
// Zweck: Wer als liegend, eingeklemmt, bewusstlos oder getragen beschrieben wird, gilt als nicht gehfähig,
// ohne dass die App noch einmal nach dem Gehen fragt. Sitzen, Stehen oder eine Verletzung allein sagen nichts
// über das Gehen. Außerdem zählt eine kurze bestätigende Antwort auf die Hand-drücken-Frage, und wer spricht, schreit,
// hustet oder nach Luft ringt, gilt als atmend.
// Die Standardtexte in core/triage_core/kern.py (und damit Lab-Messungen und iOS-App) sind unverändert;
// "extraktion" ist der vollständige Standardtext mit geänderter gehfaehig-Zeile und muss bei Änderungen dort nachgezogen werden.
export const KERN_TEXTE = {
  "extraktion": "You extract triage findings from what a paramedic just said about ONE patient (any language).\nYou get the app's last question (may be empty) and the new utterance. For EACH finding give first \"zitat\" (a short\nverbatim piece of the utterance that states it, or \"\" if not stated) and then \"wert\".\nFindings:\n- gehfaehig: can walk on their own (ja). Use nein when the utterance says the patient cannot walk OR describes them as lying (on the ground, in a pool of blood or water, under something), trapped or pinned, unconscious or unresponsive, collapsed, or carried / on a stretcher; then quote that description. Sitting, standing, being injured, rescued or in pain says nothing about walking (nicht_gesagt).\n- kritische_blutung: life-threatening / spurting / heavy external bleeding (yes); bleeding stopped, minor, or \"no severe bleeding\" (no).\n- atmet: is breathing (after opening the airway). ja also when the utterance describes breathing itself: a breathing rate, gasping or struggling for air, coughing, or the patient talking, crying, moaning or screaming; quote that.\n- atemfrequenz: breaths per minute as integer (\"8 in 15 seconds\" = 32, number words in any language -> digits); null if no number.\n- radialispuls: radial / wrist pulse palpable.\n- befolgt: follows simple commands (squeezes hand, opens eyes ON REQUEST). Merely awake, moaning, eyes open or talking is NOT stated.\n{extra}\nRules: wert is \"ja\", \"nein\" or \"nicht_gesagt\". Never guess, never infer one finding from another (only exception: gehfaehig = nein as described above). Mind negations.\nIf the paramedic corrects themselves, the LAST statement counts. Ignore statements about other patients.\nIf the app asked about a finding and the answer is short (\"yes\", \"nope\", \"no idea\"), it refers to that finding;\n\"don't know / not checked\" = nicht_gesagt.",
  "negativ": {
    "gehfaehig": "the patient is not walking right now: the quote says they cannot walk, or that they are lying down, trapped/pinned, unconscious, collapsed or being carried (sitting, standing, being rescued or being injured alone does NOT state this)"
  },
  "positiv": {
    "befolgt": "the patient follows a command, e.g. squeezes the paramedic's hand (a short confirming reply such as 'yes, he does' or 'yes he squeezes my hand' counts)",
    "atmet": "the patient is breathing (a breathing rate, gasping for air, coughing, talking, crying, moaning or screaming all state this)"
  }
} as const;

/** Parameter, die Demo und Gold-Datensatz über die Standard-Konfiguration legen. */
// alarm_vor_gehen: kritische Blutung oder Atemfrequenz außerhalb 10–30 ergibt Rot, auch bei Gehfähigkeit (Abweichung von mSTaRT).
// zahl_ungefaehr: „über 35“ zählt als Atemfrequenz 36. Beide Schalter wirken erst, wenn das Backend sie kennt.
export const GEHEN_LOCKER = { geh_konsistenz: false, kern_texte: KERN_TEXTE, alarm_vor_gehen: true, zahl_ungefaehr: true } as const;
