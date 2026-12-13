"""Methode „kern“ (Gewinner des Nachtlaufs 12./13.12.2026, BERICHT: nacht/aus_homeserver/BERICHT.md).

Idee: Das Modell ist nur der Stenograf, der Code ist der Arzt.

Pro Äußerung des Sanitäters (`schritt`):
  1. EXTRAKTION (1 Modellaufruf): je Befund {zitat, wert ∈ ja/nein/nicht_gesagt}, AF als Zahl.
     Das JSON-Schema wird per Constrained Decoding erzwungen: vLLM / LiteRT-LM „maskiert“ beim Erzeugen jedes Token,
     das nicht ins Schema passt (z. B. darf nach "wert": nur "ja", "nein" oder "nicht_gesagt" kommen).
     Die zuletzt gestellte App-Frage geht mit, damit Kurzantworten („nö“) dem richtigen Befund zugeordnet werden.
  2. PRÜFUNGEN im Code (kein Modell): Zitat wirklich gesagt? Zahl im Zitat? Kurzantwort ohne Frage? Widerspruch?
  3. GEGENCHECK (je Befund 1 kleiner Modellaufruf, oder gebündelt 1 Aufruf): „Sagt dieses Zitat wirklich X?“
     Nur „ja“ zählt – sonst bleibt der Befund offen und die App fragt nach.
  4. ENTSCHEIDUNG im Code: Zustand aktualisieren (neue Werte überschreiben alte = Korrekturen), logischer Abschluss,
     dann protokoll.label(). Sind noch Felder offen, rechnet protokoll.offen() alle noch möglichen Kategorien aus
     („Maskierung“ der Kategorien); bleibt nur eine übrig, steht das Ergebnis fest.
  5. RÜCKFRAGE im Code: das offene Feld, das im Mittel die meisten Kategorien ausschließt; bis zu `sammel_k` Felder
     werden zu einer Sammelfrage gebündelt. Die Texte stehen in FRAGE/KURZ (überschreibbar).

Jeder Schritt landet in `trace`, damit der Tab „Architektur“ der Web-App den Ablauf genau zeigen kann.
Alle Prompts und Fragetexte lassen sich über opts["kern_texte"] überschreiben (Labor / Architektur-Tab).
"""
from __future__ import annotations

import copy
import json
import re
import time

from .checks import beleg_zahl_ok, evidence_ok
from .protokoll import label, offen, pfad, schliesse
from .sprache import UEBERSETZ_SYSTEM, erkenne
from .sprache import frage_text as frage_in_sprache

BOOL = ["gehfaehig", "kritische_blutung", "atmet", "radialispuls", "befolgt"]
ORDNUNG = ["gehfaehig", "kritische_blutung", "atmet", "atemfrequenz", "radialispuls", "befolgt", "stridor"]
BERUHIGEND = {"gehfaehig": True, "kritische_blutung": False, "atmet": True, "radialispuls": True, "befolgt": True,
              "stridor": False}

# Standard-Parameter = configs/kern-v5.json aus dem Nachtlauf
STANDARD_PARAMS = {"temperature": 0, "max_tokens": 600, "variante": "mstart2025", "verifiziere": True,
                   "verify_alarm": True, "verify_sammel": False, "fragekontext": True, "politik": "wert", "sammel_k": 3,
                   "zahl_fix": True, "geh_konsistenz": True, "puls_streng": True, "rot_kurz": False, "alarm_vor_gehen": False, "zahl_ungefaehr": False,
                   "polaritaet": False, "max_runden": 6,
                   # Sprach-Layer: Rückfragen in der erkannten Sprache (False = immer Deutsch wie im Nachtlauf)
                   "sprache_auto": True, "uebersetzen": True}

NEG = re.compile(r"\b(nicht|kein\w*|nein|nee|nö|no|not|none|nothing|without|ohne|never|nie|yok|değil|hayır|ни|не|немає|"
                 r"ні|нет|لا|ليس|لم|غير|sin|nada|nunca|ningún|ninguna|cannot|can't|isn't|doesn't|won't|unable)\b|n't", re.I)

# ------------------------------------------------------------------ Texte (alle überschreibbar)
STANDARD_TEXTE: dict = {
    "extraktion": """You extract triage findings from what a paramedic just said about ONE patient (any language).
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
"don't know / not checked" = nicht_gesagt.""",
    "extra_stridor": "- stridor: inspiratory stridor / whistling breath after smoke or heat (inhalation injury).",
    "extra_puls_streng": ("- radialispuls: only if the paramedic actually FELT a pulse at the wrist. A hand squeeze or following "
                          "commands is 'befolgt', NOT a pulse."),
    "verify": ("You check one claim against what a paramedic said about ONE patient (any language). Answer \"ja\" only if "
               "the quote, read in context, clearly and explicitly states the claim about THIS patient; \"nein\" if it states "
               "the opposite or something else; \"unklar\" otherwise. JSON {\"antwort\": \"ja|nein|unklar\"}."),
    "verify_sammel": ("You check several independent claims against what a paramedic said about ONE patient (any language). "
                      "For EACH claim id answer \"ja\" only if its quote, read in context, clearly and explicitly states that "
                      "claim about THIS patient; \"nein\" if it states the opposite or something else; \"unklar\" otherwise. "
                      "Judge each claim on its own. JSON {\"c0\": \"ja|nein|unklar\", ...}."),
    # Aussagen für den Gegencheck: positiv = Befund liegt vor, negativ = liegt nicht vor
    "positiv": {"gehfaehig": "the patient can WALK on their own (sitting up or standing briefly is NOT walking)",
                "atmet": "the patient is breathing",
                "radialispuls": "a radial/wrist pulse is palpable",
                "befolgt": "the patient follows a command (e.g. squeezes hand on request)",
                "kritische_blutung": ("there is life-threatening, heavy or spurting external bleeding right now (an injury, "
                                      "amputation or blood on clothes alone does NOT state this)"),
                "stridor": "there is stridor"},
    "positiv_puls_streng": ("a pulse was actually FELT/palpated at the wrist (radial pulse) of this patient; squeezing a hand, "
                            "following commands, moving, talking, skin colour or 'looks stable' do NOT state a pulse"),
    "negativ": {"kritische_blutung": "there is NO life-threatening/heavy bleeding", "stridor": "there is NO stridor",
                "gehfaehig": "the patient cannot walk", "atmet": "the patient is not breathing",
                "radialispuls": "no radial pulse", "befolgt": "the patient does not follow commands"},
    # Rückfragen: [erste Frage, Nachhaken]
    "frage": {
        "gehfaehig": ["Kann die Person selbst gehen?", "Bitte sie aufzustehen und ein paar Schritte zu gehen – klappt das?"],
        "kritische_blutung": ["Gibt es eine starke, lebensbedrohliche Blutung?", "Spritzt oder läuft Blut stark aus einer Wunde – ja oder nein?"],
        "atmet": ["Atmet die Person (nach Freimachen der Atemwege)?", "Kopf überstrecken, sehen, hören, fühlen – ist Atmung da?"],
        "atemfrequenz": ["Wie schnell atmet sie pro Minute?", "Zähl 15 Sekunden die Atemzüge und sag mir die Zahl."],
        "radialispuls": ["Ist der Puls am Handgelenk tastbar?", "Zwei Finger innen ans Handgelenk, daumenseitig – spürst du einen Puls?"],
        "befolgt": ["Befolgt die Person Aufforderungen, z. B. drückt sie deine Hand?", "Sag ihr: ‚Drück meine Hand.‘ – macht sie das?"],
        "stridor": ["Gibt es ein pfeifendes Atemgeräusch (Stridor) nach Rauch-/Hitzeeinwirkung?", "Hörst du beim Einatmen ein Pfeifen?"],
    },
    # Bausteine der Sammelfrage („Noch kurz: …“)
    "kurz": {"gehfaehig": "Kann sie selbst gehen?", "kritische_blutung": "Starke Blutung?", "atmet": "Atmet sie?",
             "atemfrequenz": "Atemfrequenz pro Minute?", "radialispuls": "Puls am Handgelenk tastbar?",
             "befolgt": "Befolgt sie Aufforderungen (Hand drücken)?", "stridor": "Pfeifendes Atemgeräusch (Stridor)?"},
    "sammel_einleitung": "Noch kurz:",
}

VERIFY_SCHEMA = {"type": "object", "properties": {"antwort": {"enum": ["ja", "nein", "unklar"]}}, "required": ["antwort"]}


def texte(opts: dict | None) -> dict:
    """Standardtexte, überlagert mit opts['kern_texte'] (auch nur einzelne Einträge in positiv/frage/… möglich)."""
    t = copy.deepcopy(STANDARD_TEXTE)
    for k, v in ((opts or {}).get("kern_texte") or {}).items():
        if isinstance(v, dict) and isinstance(t.get(k), dict):
            t[k].update({kk: vv for kk, vv in v.items() if vv not in (None, "")})
        elif v not in (None, ""):
            t[k] = v
    return t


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


def system_prompt(opts: dict | None, variante: str) -> str:
    p = {**STANDARD_PARAMS, **(opts or {})}
    t = texte(opts)
    extra = [t["extra_stridor"] if variante == "feldkh" else "", t["extra_puls_streng"] if p.get("puls_streng") else ""]
    return t["extraktion"].replace("{extra}", "\n".join(x for x in extra if x))


def _json(s: str) -> dict:
    try:
        return json.loads(s[s.find("{"): s.rfind("}") + 1])
    except Exception:  # noqa: BLE001
        return {}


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


def bewerte_fragen(s: dict, var: str, uebersprungen: set, politik: str) -> list[dict]:
    """Alle offenen Felder mit ihrem Entscheidungswert: Wie viele Kategorien bleiben im Mittel noch möglich,
    wenn ich danach frage? Kleiner = besser. Felder, deren Antwort nichts ändert, fliegen raus."""
    s = schliesse(s)
    felder = [f for f in ORDNUNG if (f != "stridor" or var == "feldkh") and s.get(f) is None]
    if var == "start":
        felder = [f for f in felder if f != "kritische_blutung"]
    jetzt = len(offen(s, var))
    out = []
    for i, f in enumerate(felder):
        werte = [5, 20, 40] if f == "atemfrequenz" else [True, False]
        je = {str(w): sorted(offen({**s, f: w}, var)) for w in werte}
        sc = sum(len(v) for v in je.values()) / len(werte)
        nuetzlich = sc < jetzt - 1e-9
        out.append({"feld": f, "erwartet_offen": round(sc, 2), "je_antwort": je, "nuetzlich": nuetzlich,
                    "uebersprungen": f in uebersprungen, "rang": None, "_i": i})
    kand = [x for x in out if x["nuetzlich"] and not x["uebersprungen"]]
    kand.sort(key=lambda x: ((x["erwartet_offen"] if politik == "wert" else 0), x["_i"]))
    for r, x in enumerate(kand):
        x["rang"] = r + 1
    for x in out:
        x.pop("_i")
    return out


def schritt(text: str, state: dict | None, *, chat, opts: dict | None = None, audio_b64: str | None = None) -> dict:
    """Eine Äußerung verarbeiten. chat(messages, json_schema=None, temperature=0.0, audio_b64=None) -> str."""
    t0 = time.perf_counter()
    p = {**STANDARD_PARAMS, **{k: v for k, v in (opts or {}).items() if v is not None}}
    var = p.get("variante") or "mstart2025"
    T = texte(opts)
    POS = {**T["positiv"], **({"radialispuls": T["positiv_puls_streng"]} if p.get("puls_streng") else {})}
    NEGT = T["negativ"]
    st = dict(state or {})
    s = dict(st.get("felder") or {})
    s_vorher = dict(s)
    gefragt = list(st.get("gefragt") or [])
    trace: dict = {"variante": var, "llm": [], "pruefungen": [], "zustand_vorher": s_vorher}

    # ---------------- 1. Extraktion
    system = system_prompt(opts, var)
    frage_text = (st.get("frage_text") or "") if p.get("fragekontext") else ""
    user = json.dumps({"app_frage": frage_text, "gesagt": text}, ensure_ascii=False)
    sch = schema(var == "feldkh")
    t1 = time.perf_counter()
    roh = chat([{"role": "system", "content": system}, {"role": "user", "content": user}], json_schema=sch,
               temperature=float(p.get("temperature", 0)), audio_b64=audio_b64)
    d = _json(roh)
    trace["llm"].append({"zweck": "extraktion", "system": system, "user": user, "schema": sch, "antwort": roh,
                         "ms": round((time.perf_counter() - t1) * 1000)})
    trace["extraktion"] = d

    def log(feld, schritt_name, ergebnis, detail, zitat=None, wert=None):
        trace["pruefungen"].append({"feld": feld, "schritt": schritt_name, "ergebnis": ergebnis, "detail": detail,
                                    "zitat": zitat, "wert": wert})

    # ---------------- 2. Prüfungen im Code
    neu: dict = {}
    for f, v in (d or {}).items():
        if not isinstance(v, dict):
            continue
        z = (v.get("zitat") or "").strip()
        if f == "atemfrequenz":
            n = v.get("zahl")
            if n is None or isinstance(n, bool):
                continue
            grund = None if (evidence_ok(z, text) or not text.strip()) else "Zitat nicht gesagt"
            # zahl_ungefaehr: „über 35“ → 36 und „unter 10“ → 9 gelten als belegt (Zahl ± 1 steht im Zitat)
            belegt = beleg_zahl_ok(n, z) or (p.get("zahl_ungefaehr") and (beleg_zahl_ok(n - 1, z) or beleg_zahl_ok(n + 1, z)))
            grund = grund or (None if belegt else "Zahl steht nicht im Zitat")
            grund = grund or (None if 0 <= n <= 80 else "außerhalb 0–80")
            log(f, "beleg", "verworfen" if grund else "ok", grund or "Zitat gesagt, Zahl passt", z, n)
            if not grund:
                neu[f] = int(n)
            continue
        w = v.get("wert")
        if w not in ("ja", "nein"):
            continue
        wert = w == "ja"
        grund = None if (evidence_ok(z, text) or not text.strip()) else "Zitat nicht gesagt"
        if not grund and p.get("polaritaet") and wert == BERUHIGEND.get(f):
            hat_neg = bool(NEG.search(z))
            if (wert is True and hat_neg) or (wert is False and not hat_neg):
                grund = "Polarität fraglich"
        log(f, "beleg", "verworfen" if grund else "ok", grund or "Zitat steht wörtlich im Gesagten", z, w)
        if not grund:
            neu[f] = wert

    # ---------------- 3. Absichern + Gegencheck
    out: dict = {}
    pruef: list = []
    for f, w in neu.items():
        z = ((d.get(f) or {}).get("zitat") or "").strip()
        kurz = len(z.split()) < 2
        if f not in gefragt and kurz and not (f == "atemfrequenz" and p.get("zahl_fix")):
            log(f, "kurzantwort", "verworfen", "Ein-Wort-Zitat, aber nach diesem Feld wurde nicht gefragt", z, w)
            continue
        if f != "atemfrequenz" and s.get(f) is not None and s.get(f) != w and f not in gefragt and w == BERUHIGEND.get(f):
            log(f, "entwarnung", "verworfen", "würde einen Alarmwert ungefragt entwarnen", z, w)
            continue
        if p.get("verifiziere") and f != "atemfrequenz" and (w == BERUHIGEND.get(f) or p.get("verify_alarm")) \
                and not (f in gefragt and kurz):
            pruef.append((f, w, z))
            continue
        out[f] = w

    if pruef:
        if p.get("verify_sammel") and len(pruef) > 1:
            claims = {f"c{i}": {"zitat": z, "aussage": POS[f] if w else NEGT[f]} for i, (f, w, z) in enumerate(pruef)}
            sch_s = {"type": "object", "properties": {k: {"enum": ["ja", "nein", "unklar"]} for k in claims},
                     "required": list(claims)}
            u = json.dumps({"gesagt": text, "behauptungen": claims}, ensure_ascii=False)
            t1 = time.perf_counter()
            r = chat([{"role": "system", "content": T["verify_sammel"]}, {"role": "user", "content": u}],
                     json_schema=sch_s, temperature=0.0)
            a = _json(r)
            trace["llm"].append({"zweck": "gegencheck (gebündelt)", "system": T["verify_sammel"], "user": u,
                                 "schema": sch_s, "antwort": r, "ms": round((time.perf_counter() - t1) * 1000)})
            antworten = {f: a.get(f"c{i}", "unklar") for i, (f, _w, _z) in enumerate(pruef)}
        else:
            antworten = {}
            for f, w, z in pruef:
                aussage = POS[f] if w else NEGT[f]
                u = json.dumps({"gesagt": text, "zitat": z, "aussage": aussage}, ensure_ascii=False)
                t1 = time.perf_counter()
                r = chat([{"role": "system", "content": T["verify"]}, {"role": "user", "content": u}],
                         json_schema=VERIFY_SCHEMA, temperature=0.0)
                antworten[f] = _json(r).get("antwort", "unklar")
                trace["llm"].append({"zweck": f"gegencheck {f}", "feld": f, "system": T["verify"], "user": u,
                                     "schema": VERIFY_SCHEMA, "antwort": r, "ms": round((time.perf_counter() - t1) * 1000)})
        for f, w, z in pruef:
            aussage = POS[f] if w else NEGT[f]
            ok = antworten.get(f) == "ja"
            log(f, "gegencheck", "ok" if ok else "verworfen", f"„{aussage}“ → Modell sagt {antworten.get(f)}", z,
                "ja" if w else "nein")
            if ok:
                out[f] = w

    if p.get("geh_konsistenz") and out.get("gehfaehig") is True and "gehfaehig" not in gefragt:
        probe = {**s, **{k: v for k, v in out.items() if k != "gehfaehig"}}
        if rot_zeichen({**probe, "atmet": probe.get("atmet", True)}, var) or probe.get("atmet") is False:
            out.pop("gehfaehig")
            log("gehfaehig", "konsistenz", "verworfen", "gehfähig = ja passt nicht zu einem Alarmbefund → nachfragen")

    # ---------------- 4. Zustand + Entscheidung
    s.update(out)
    s = schliesse(s)
    kat = label(s, var)
    mog = offen(s, var)
    trace["uebernommen"] = out
    trace["zustand"] = s
    trace["pfad"] = pfad(s, var)
    trace["moeglich"] = sorted(mog, key=["rot", "schwarz", "gelb", "gruen"].index) if mog else []
    grund = "Protokoll vollständig durchlaufen" if kat else None
    if kat is None and len(mog) == 1:
        kat = next(iter(mog))
        grund = "Nur noch eine Kategorie möglich – fehlende Felder ändern nichts mehr"
    if kat is None and p.get("rot_kurz") and rot_zeichen(s, var) and s.get("gehfaehig") is not True:
        kat, grund = "rot", "Rot-Kurzschluss"
    # alarm_vor_gehen (Abweichung vom mSTaRT-Ablauf, standardmäßig aus): Kritische Blutung oder eine Atemfrequenz
    # > 30 bzw. < 10 ergibt Rot, auch wenn die Person gehen kann oder das Gehen noch offen ist. Fehlender Puls und
    # „befolgt nicht“ zählen hier bewusst nicht (z. B. verängstigtes Kind, das gehen kann, bleibt Grün).
    if p.get("alarm_vor_gehen") and kat in (None, "gruen") and var != "start":
        af = s.get("atemfrequenz")
        if s.get("kritische_blutung") is True or (s.get("atmet") is not False and af is not None and (af > 30 or 0 < af < 10)):
            kat, grund = "rot", "Kritische Blutung oder Atemfrequenz außerhalb 10–30 geht vor Gehfähigkeit"
    trace["entscheidung"] = grund

    # ---------------- 5. Rückfrage
    ueb = set(st.get("uebersprungen") or [])
    nach = set(st.get("nachgehakt") or [])
    frage, felder = None, []
    nachhaken = False
    bewertung: list = []
    if kat is None:
        for g in gefragt:  # gefragt, aber nicht beantwortet: einmal nachhaken, dann überspringen
            if s.get(g) is None and g not in out:
                (ueb.add(g) if g in nach else felder.append(g))
        bewertung = bewerte_fragen(s, var, ueb, p.get("politik", "wert"))
        rang = [x["feld"] for x in sorted((x for x in bewertung if x["rang"]), key=lambda x: x["rang"])]
        k = int(p.get("sammel_k", 3))
        felder = [f for f in rang if f in felder][:k]
        felder += [f for f in rang if f not in felder][: max(0, k - len(felder))]
        if len(felder) == 1:
            f = felder[0]
            nachhaken = f in nach or f in gefragt
            frage = T["frage"][f][1] if nachhaken else T["frage"][f][0]
        elif felder:
            frage = T["sammel_einleitung"] + " " + " ".join(T["kurz"][f] for f in felder)

    # ---------------- 6. Sprache: Rückfrage in der Sprache des Sanitäters
    frage_de = frage
    sp = erkenne(text, vorher=st.get("sprache"), audio=p.get("_audio_sprache"),
                 standard=p.get("sprache_standard") or "de", audio_entschieden=bool(p.get("_audio_entschieden")))
    if p.get("sprache"):  # fest eingestellt
        sp = {**sp, "code": p["sprache"], "quelle": "fest"}
    trace["sprache"] = sp
    if frage and p.get("sprache_auto", True) and sp["code"] != "de":
        uebersetzt = frage_in_sprache(felder, nachhaken, sp["code"])
        if uebersetzt is None and p.get("uebersetzen", True) and chat is not None:
            sysu = UEBERSETZ_SYSTEM.format(name=sp["name"], code=sp["code"])
            t1 = time.perf_counter()
            roh_u = chat([{"role": "system", "content": sysu}, {"role": "user", "content": frage}], temperature=0.0)
            uebersetzt = (roh_u or "").strip().split("\n")[0].strip(" \"„“”'`") or None
            trace["llm"].append({"zweck": "übersetzung", "system": sysu, "user": frage, "schema": None, "antwort": roh_u,
                                 "ms": round((time.perf_counter() - t1) * 1000)})
        frage = uebersetzt or frage
    # Englische Fassung für Oberflächen, die durchgehend englisch sind (Demo): zeigt, was gefragt wird.
    frage_en = frage_in_sprache(felder, nachhaken, "en") if frage_de else None
    trace["fragewahl"] = bewertung
    trace["frage"] = frage
    trace["gefragte_felder"] = felder

    vorl = kat or next((k for k in ("rot", "schwarz", "gelb", "gruen") if k in mog), "rot")
    nst = {"felder": s, "gefragt": felder, "frage_text": frage, "sprache": sp["code"], "uebersprungen": sorted(ueb),
           "nachgehakt": sorted(nach | {f for f in felder if f in gefragt})}
    checks = [{"feld": x["feld"], "check": x["schritt"], "ergebnis": x["ergebnis"],
               "detail": f"{x['feld']}: „{x.get('zitat') or ''}“→{x.get('wert')} {x['detail']}"} for x in trace["pruefungen"]]
    return {"harness": "kern", "text": text, "kategorie": kat, "vorlaeufig": vorl, "moeglich": trace["moeglich"],
            "frage": frage, "frage_de": frage_de, "frage_en": frage_en, "sprache": sp, "naechstes_feld": felder[0] if len(felder) == 1 else None, "gefragte_felder": felder,
            "state": nst, "felder": s, "felder_roh": d, "checks": checks, "llm_roh": [x["antwort"] for x in trace["llm"]],
            "pfad": [f"{x['frage']} {x['wert'] if x['wert'] is not None else '?'} → {x['kategorie'] or x['ergebnis']}" for x in trace["pfad"]],
            "system_prompt": system, "user_nachricht": user, "modellaufrufe": len(trace["llm"]),
            "trace": trace, "ms": round((time.perf_counter() - t0) * 1000)}
