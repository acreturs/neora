"""Kandidat "kern": Dialogkern im Code (Fable-Ideen 2–6, Codex 4–7).

- Feldweise Extraktion: je Feld {zitat, wert ∈ ja/nein/nicht_gesagt} (Zitat VOR Wert, kein Fall/Kategorie im Schema),
  AF als Zahl. Die zuletzt gestellte Frage der App geht mit ans Modell (Fable-Befund 1).
- Prüfungen im Code: Zitat wörtlich gesagt, Zahl im Zitat, Polaritätscheck für BERUHIGENDE Werte (asymmetrisch).
- Zustand: neue Werte überschreiben alte (Korrekturen), logischer Abschluss (protokoll.schliesse).
- Entscheidung: protokoll.label(variante); sonst offen() -> ist nur noch eine Kategorie möglich: fertig.
- Rot-Kurzschluss (params.rot_kurz, Default an): Rot-Zeichen bei atmendem Patienten und gehfähig unbekannt -> rot.
- Fragepolitik (params.politik: "wert" | "reihenfolge"): Feld mit minimaler erwarteter Zahl noch möglicher
  Kategorien; Gleichstand nach Protokollreihenfolge. Nachhaken einmal, danach Feld überspringen.
- Variante: params.variante oder per Testset (protokoll.SET_VARIANTE).
"""
from __future__ import annotations

import json, re, sys, time
from pathlib import Path

HIER = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HIER))
sys.path.insert(0, str(HIER / "core"))
from protokoll import SET_VARIANTE, label, offen, schliesse  # noqa: E402
from triage_core.checks import beleg_zahl_ok, evidence_ok  # noqa: E402

BOOL = ["gehfaehig", "kritische_blutung", "atmet", "radialispuls", "befolgt"]
ORDNUNG = ["gehfaehig", "kritische_blutung", "atmet", "atemfrequenz", "radialispuls", "befolgt", "stridor"]
BERUHIGEND = {"gehfaehig": True, "kritische_blutung": False, "atmet": True, "radialispuls": True, "befolgt": True,
              "stridor": False}
FRAGE = {
    "gehfaehig": ("Kann die Person selbst gehen?", "Bitte sie aufzustehen und ein paar Schritte zu gehen – klappt das?"),
    "kritische_blutung": ("Gibt es eine starke, lebensbedrohliche Blutung?", "Spritzt oder läuft Blut stark aus einer Wunde – ja oder nein?"),
    "atmet": ("Atmet die Person (nach Freimachen der Atemwege)?", "Kopf überstrecken, sehen, hören, fühlen – ist Atmung da?"),
    "atemfrequenz": ("Wie schnell atmet sie pro Minute?", "Zähl 15 Sekunden die Atemzüge und sag mir die Zahl."),
    "radialispuls": ("Ist der Puls am Handgelenk tastbar?", "Zwei Finger innen ans Handgelenk, daumenseitig – spürst du einen Puls?"),
    "befolgt": ("Befolgt die Person Aufforderungen, z. B. drückt sie deine Hand?", "Sag ihr: ‚Drück meine Hand.‘ – macht sie das?"),
    "stridor": ("Gibt es ein pfeifendes Atemgeräusch (Stridor) nach Rauch-/Hitzeeinwirkung?", "Hörst du beim Einatmen ein Pfeifen?"),
}
NEG = re.compile(r"\b(nicht|kein\w*|nein|nee|nö|no|not|none|nothing|without|ohne|never|nie|yok|değil|hayır|ни|не|немає|"
                 r"ні|нет|لا|ليس|لم|غير|sin|nada|nunca|ningún|ninguna|cannot|can't|isn't|doesn't|won't|unable)\b|n't", re.I)

SYSTEM = """You extract triage findings from what a paramedic just said about ONE patient (any language).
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
"don't know / not checked" = nicht_gesagt."""
EXTRA_STRIDOR = "- stridor: inspiratory stridor / whistling breath after smoke or heat (inhalation injury)."


POSITIV = {"gehfaehig": "the patient can WALK on their own (sitting up or standing briefly is NOT walking)", "atmet": "the patient is breathing",
           "radialispuls": "a radial/wrist pulse is palpable", "befolgt": "the patient follows a command (e.g. squeezes hand on request)",
           "kritische_blutung": "there is life-threatening, heavy or spurting external bleeding right now (an injury, amputation or blood on clothes alone does NOT state this)", "stridor": "there is stridor"}
# V11: Puls nur, wenn wirklich am Handgelenk getastet (Händedruck/Befolgen/Hautfarbe ist KEIN Puls)
POSITIV_PULS_STRENG = ("a pulse was actually FELT/palpated at the wrist (radial pulse) of this patient; squeezing a hand, "
                       "following commands, moving, talking, skin colour or 'looks stable' do NOT state a pulse")
EXTRA_PULS_STRENG = ("- radialispuls: only if the paramedic actually FELT a pulse at the wrist. A hand squeeze or following "
                     "commands is 'befolgt', NOT a pulse.")
NEGATIV = {"kritische_blutung": "there is NO life-threatening/heavy bleeding", "stridor": "there is NO stridor",
           "gehfaehig": "the patient cannot walk", "atmet": "the patient is not breathing",
           "radialispuls": "no radial pulse", "befolgt": "the patient does not follow commands"}
VERIFY_SYS = ("You check one claim against what a paramedic said about ONE patient (any language). Answer \"ja\" only if "
              "the quote, read in context, clearly and explicitly states the claim about THIS patient; \"nein\" if it states "
              "the opposite or something else; \"unklar\" otherwise. JSON {\"antwort\": \"ja|nein|unklar\"}.")
VERIFY_SYS_SAMMEL = ("You check several independent claims against what a paramedic said about ONE patient (any language). "
                     "For EACH claim id answer \"ja\" only if its quote, read in context, clearly and explicitly states that "
                     "claim about THIS patient; \"nein\" if it states the opposite or something else; \"unklar\" otherwise. "
                     "Judge each claim on its own. JSON {\"c0\": \"ja|nein|unklar\", ...}.")
VERIFY_SCHEMA = {"type": "object", "properties": {"antwort": {"enum": ["ja", "nein", "unklar"]}}, "required": ["antwort"]}


def schema(mit_stridor: bool) -> dict:
    b = {"type": "object", "properties": {"zitat": {"type": "string"}, "wert": {"enum": ["ja", "nein", "nicht_gesagt"]}},
         "required": ["zitat", "wert"]}
    props = {f: b for f in BOOL}
    props["atemfrequenz"] = {"type": "object", "properties": {"zitat": {"type": "string"},
                                                              "zahl": {"anyOf": [{"type": "integer"}, {"type": "null"}]}},
                             "required": ["zitat", "zahl"]}
    if mit_stridor:
        props["stridor"] = b
    order = ["gehfaehig", "kritische_blutung", "atmet", "atemfrequenz", "radialispuls", "befolgt"] + (["stridor"] if mit_stridor else [])
    return {"type": "object", "properties": {k: props[k] for k in order}, "required": order}


def pruefe(d: dict, text: str, polaritaet: bool) -> tuple[dict, list]:
    neu, log = {}, []
    for f, v in (d or {}).items():
        if not isinstance(v, dict):
            continue
        z = (v.get("zitat") or "").strip()
        if f == "atemfrequenz":
            n = v.get("zahl")
            if n is None or isinstance(n, bool):
                continue
            grund = None if evidence_ok(z, text) else "Zitat nicht gesagt"
            grund = grund or (None if beleg_zahl_ok(n, z) else "Zahl passt nicht")
            grund = grund or (None if 0 <= n <= 80 else "Bereich")
            log.append({"feld": f, "ergebnis": "verworfen" if grund else "ok", "detail": f"„{z}“→{n} {grund or ''}"})
            if not grund:
                neu[f] = int(n)
            continue
        w = v.get("wert")
        if w not in ("ja", "nein"):
            continue
        wert = w == "ja"
        grund = None if evidence_ok(z, text) else "Zitat nicht gesagt"
        if not grund and polaritaet and wert == BERUHIGEND.get(f):
            hat_neg = bool(NEG.search(z))
            # beruhigend "ja" (geht/atmet/Puls/befolgt) darf keine Verneinung tragen; beruhigend "nein" (Blutung) braucht eine
            if (wert is True and hat_neg) or (wert is False and not hat_neg):
                grund = "Polarität fraglich"
        log.append({"feld": f, "ergebnis": "verworfen" if grund else "ok", "detail": f"„{z}“→{w} {grund or ''}"})
        if not grund:
            neu[f] = wert
    return neu, log


def rot_zeichen(s: dict, var: str) -> bool:
    af = s.get("atemfrequenz")
    if s.get("kritische_blutung") is True and var != "start":
        return True
    if s.get("atmet") is False and var == "feldkh":
        return True
    if s.get("atmet") is not False and af is not None and (af > 30 or (af < 10 and af > 0 and var != "start")):
        return True
    if s.get("atmet") is True or (af or 0) > 0:
        if s.get("radialispuls") is False or s.get("befolgt") is False or (var == "feldkh" and s.get("stridor") is True):
            return True
    return False


def naechste(s: dict, var: str, uebersprungen: set, politik: str) -> list[str]:
    """Offene Felder mit Entscheidungswert, bestes zuerst (erwartete Zahl noch möglicher Kategorien)."""
    s = schliesse(s)
    felder = [f for f in ORDNUNG if (f != "stridor" or var == "feldkh") and s.get(f) is None and f not in uebersprungen]
    if var == "start":
        felder = [f for f in felder if f != "kritische_blutung"]
    jetzt = len(offen(s, var))
    bew = []
    for i, f in enumerate(felder):
        werte = [5, 20, 40] if f == "atemfrequenz" else [True, False]
        sc = sum(len(offen({**s, f: w}, var)) for w in werte) / len(werte)
        if sc < jetzt - 1e-9:
            bew.append((sc if politik == "wert" else 0, i, f))
    return [f for _, _, f in sorted(bew)]


KURZ = {"gehfaehig": "Kann sie selbst gehen?", "kritische_blutung": "Starke Blutung?", "atmet": "Atmet sie?",
        "atemfrequenz": "Atemfrequenz pro Minute?", "radialispuls": "Puls am Handgelenk tastbar?",
        "befolgt": "Befolgt sie Aufforderungen (Hand drücken)?", "stridor": "Pfeifendes Atemgeräusch (Stridor)?"}


def fabrik(cfg, chat_fuer_modell, chat_raw):
    p = cfg.get("params") or {}
    var = p.get("variante") or SET_VARIANTE.get(cfg.get("_set", ""), "mstart2025")
    modell = cfg.get("model", "medgemma-e4b")
    chat = chat_fuer_modell(modell)
    rot_kurz = p.get("rot_kurz", True)
    polaritaet = p.get("polaritaet", True)
    politik = p.get("politik", "wert")
    mit_frage = p.get("fragekontext", True)
    verify = p.get("verifiziere", True)
    verify_alarm = p.get("verify_alarm", False)
    zahl_fix = p.get("zahl_fix", False)  # V4a: Kurzzitat-Regel nicht für AF-Zahlen
    geh_konsistenz = p.get("geh_konsistenz", False)  # V4b: gehfähig=ja nicht bei Alarmbefund, dann nachfragen  # V3: auch Alarmwerte bestätigen; unbestätigt -> unbekannt -> Rückfrage
    sammel_k = int(p.get("sammel_k", 1))
    verify_sammel = p.get("verify_sammel", False)  # V9: alle Bestätigungen in einem Aufruf
    verify_lazy = p.get("verify_lazy", False)  # V13: nur entscheidungsrelevante Werte verifizieren
    sch = schema(var == "feldkh")
    puls_streng = p.get("puls_streng", False)  # V11
    af0 = p.get("af0_stillstand", False)  # V18 (explorativ, Runde 9): AF = 0 ⇒ atmet = nein
    POS = {**POSITIV, **({"radialispuls": POSITIV_PULS_STRENG} if puls_streng else {})}
    system = SYSTEM.replace("{extra}", "\n".join(x for x in (EXTRA_STRIDOR if var == "feldkh" else "",
                                                          EXTRA_PULS_STRENG if puls_streng else "") if x))

    def bestaetigt(f, wert, zitat, text):
        """Mikroprompt: sagt das Zitat wirklich den beruhigenden Wert aus? (nur ja zählt)"""
        aussage = POS[f] if wert else NEGATIV[f]
        u = json.dumps({"gesagt": text, "zitat": zitat, "aussage": aussage}, ensure_ascii=False)
        r = chat([{"role": "system", "content": VERIFY_SYS}, {"role": "user", "content": u}], json_schema=VERIFY_SCHEMA,
                 temperature=0.0)
        try:
            return json.loads(r[r.find("{"): r.rfind("}") + 1]).get("antwort") == "ja"
        except Exception:  # noqa: BLE001
            return False

    def bestaetigt_sammel(pruef, text):
        """V9: alle zu prüfenden Behauptungen in EINEM Aufruf (Latenz). pruef: [(f, wert, zitat)] -> {f: bool}"""
        claims = {f"c{i}": {"zitat": z, "aussage": POS[f] if w else NEGATIV[f]} for i, (f, w, z) in enumerate(pruef)}
        sch_s = {"type": "object", "properties": {k: {"enum": ["ja", "nein", "unklar"]} for k in claims},
                 "required": list(claims)}
        u = json.dumps({"gesagt": text, "behauptungen": claims}, ensure_ascii=False)
        r = chat([{"role": "system", "content": VERIFY_SYS_SAMMEL}, {"role": "user", "content": u}], json_schema=sch_s,
                 temperature=0.0)
        try:
            a = json.loads(r[r.find("{"): r.rfind("}") + 1])
        except Exception:  # noqa: BLE001
            a = {}
        return {f: a.get(f"c{i}") == "ja" for i, (f, _w, _z) in enumerate(pruef)}

    def absichern(neu, d, s, gefragt, text, log):
        out, pruef = {}, []
        for f, w in neu.items():
            z = ((d.get(f) or {}).get("zitat") or "").strip()
            kurz = len(z.split()) < 2
            if f not in gefragt and kurz and not (f == "atemfrequenz" and zahl_fix):
                log.append({"feld": f, "ergebnis": "verworfen", "detail": f"„{z}“ Kurzantwort, Feld nicht gefragt"})
                continue
            if f != "atemfrequenz" and s.get(f) is not None and s.get(f) != w and f not in gefragt and w == BERUHIGEND.get(f):
                log.append({"feld": f, "ergebnis": "verworfen", "detail": f"„{z}“ würde Alarmwert entwarnen, nicht gefragt"})
                continue
            if verify and f != "atemfrequenz" and (w == BERUHIGEND.get(f) or verify_alarm) and not (f in gefragt and kurz):
                pruef.append((f, w, z))
                continue
            out[f] = w
        if pruef and verify_lazy:
            # V13: nur entscheidungsrelevante Werte prüfen. Ist das Label mit und ohne Feld f bereits gleich und
            # festgelegt (unter Annahme der übrigen noch offenen Werte), wird f NICHT übernommen (= unbekannt, sicher)
            # und nicht geprüft. Sonst Einzelprüfung wie bisher. Verwerfen erzeugt nie einen Wert → keine Untertriage-Quelle.
            offen_p = list(pruef)
            if verify_sammel:  # V13b: Relevanz einmal (übrige Werte angenommen), dann relevante in EINEM Aufruf
                relevant = []
                for f, w, z in pruef:
                    basis = {**s, **out, **{g: v for g, v, _ in pruef if g != f}}
                    ohne = label(schliesse(basis), var)
                    if ohne is not None and label(schliesse({**basis, f: w}), var) == ohne:
                        log.append({"feld": f, "ergebnis": "verworfen", "detail": f"„{z}“→{w} nicht entscheidungsrelevant (lazy)"})
                    else:
                        relevant.append((f, w, z))
                ok = bestaetigt_sammel(relevant, text) if len(relevant) > 1 else {f: bestaetigt(f, w, z, text) for f, w, z in relevant}
                for f, w, z in relevant:
                    if ok.get(f):
                        out[f] = w
                    else:
                        log.append({"feld": f, "ergebnis": "verworfen", "detail": f"„{z}“→{w} nicht bestätigt"})
                return out
            while offen_p:
                f, w, z = offen_p.pop(0)
                rest = {g: v for g, v, _ in offen_p}
                basis = {**s, **out, **rest}
                mit = label(schliesse({**basis, f: w}), var)
                ohne_s = {k: v for k, v in basis.items() if k != f}
                ohne = label(schliesse(ohne_s), var)
                if ohne is not None and mit == ohne:
                    log.append({"feld": f, "ergebnis": "verworfen", "detail": f"„{z}“→{w} nicht entscheidungsrelevant (lazy)"})
                    continue
                if bestaetigt(f, w, z, text):
                    out[f] = w
                else:
                    log.append({"feld": f, "ergebnis": "verworfen", "detail": f"„{z}“→{w} nicht bestätigt"})
            return out
        if pruef:
            if verify_sammel and len(pruef) > 1:
                ok = bestaetigt_sammel(pruef, text)
            else:
                ok = {f: bestaetigt(f, w, z, text) for f, w, z in pruef}
            for f, w, z in pruef:
                if ok.get(f):
                    out[f] = w
                else:
                    log.append({"feld": f, "ergebnis": "verworfen", "detail": f"„{z}“→{w} nicht bestätigt"})
        return out

    def schritt(text, state):
        t0 = time.perf_counter()
        st = dict(state or {})
        s = dict(st.get("felder") or {})
        gefragt = list(st.get("gefragt") or [])
        user = json.dumps({"app_frage": (st.get("frage_text") or "") if mit_frage else "", "gesagt": text}, ensure_ascii=False)
        roh = chat([{"role": "system", "content": system}, {"role": "user", "content": user}], json_schema=sch,
                   temperature=float(p.get("temperature", 0)))
        try:
            d = json.loads(roh[roh.find("{"): roh.rfind("}") + 1])
        except Exception:  # noqa: BLE001
            d = {}
        neu, log = pruefe(d, text, polaritaet)
        neu = absichern(neu, d, s, gefragt, text, log)
        if geh_konsistenz and neu.get("gehfaehig") is True and "gehfaehig" not in gefragt:
            probe = {**s, **{k: v for k, v in neu.items() if k != "gehfaehig"}}
            if rot_zeichen({**probe, "atmet": probe.get("atmet", True)}, var) or probe.get("atmet") is False:
                neu.pop("gehfaehig")
                log.append({"feld": "gehfaehig", "ergebnis": "verworfen", "detail": "gehfähig=ja widerspricht Alarmbefund → nachfragen"})
        s.update(neu)
        if af0 and s.get("atemfrequenz") == 0 and s.get("atmet") is not False:
            s["atmet"] = False
            log.append({"feld": "atmet", "ergebnis": "ok", "detail": "AF = 0 ⇒ atmet = nein (V18)"})
        s = schliesse(s)
        kat = label(s, var)
        mog = offen(s, var)
        if kat is None and len(mog) == 1:
            kat = next(iter(mog))
        if kat is None and rot_kurz and rot_zeichen(s, var) and s.get("gehfaehig") is not True:
            kat = "rot"
        ueb = set(st.get("uebersprungen") or [])
        nach = set(st.get("nachgehakt") or [])
        frage, felder = None, []
        if kat is None:
            for g in gefragt:  # gefragt, aber nicht beantwortet: einmal nachhaken, dann überspringen
                if s.get(g) is None and g not in neu:
                    (ueb.add(g) if g in nach else felder.append(g))
            rang = [f for f in naechste(s, var, ueb, politik) if f not in felder]
            felder = [f for f in naechste(s, var, ueb, politik) if f in felder][:sammel_k]
            felder += rang[: max(0, sammel_k - len(felder))]
            if len(felder) == 1:
                f = felder[0]
                frage = FRAGE[f][1] if f in nach or f in gefragt else FRAGE[f][0]
            elif felder:
                frage = "Noch kurz: " + " ".join(KURZ[f] for f in felder)
        vorl = kat or next((k for k in ("rot", "schwarz", "gelb", "gruen") if k in mog), "rot")
        nst = {"felder": s, "gefragt": felder, "frage_text": frage, "uebersprungen": sorted(ueb),
               "nachgehakt": sorted(nach | {f for f in felder if f in gefragt})}
        return {"kategorie": kat, "vorlaeufig": vorl, "frage": frage, "naechstes_feld": felder[0] if len(felder) == 1 else None,
                "gefragte_felder": felder, "state": nst,
                "checks": [{"ergebnis": x["ergebnis"], "detail": x["feld"] + ": " + x["detail"]} for x in log],
                "felder": s, "llm_roh": [roh], "ms": round((time.perf_counter() - t0) * 1000)}
    return schritt
