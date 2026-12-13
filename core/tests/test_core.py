import json

from triage_core import run
from triage_core.checks import evidence_ok
from triage_core.engine import decide
from triage_core.metrics import summarize
from triage_core.numbers import word_to_int
from triage_core.rules_extract import extract


def test_tree_paths():
    assert decide({"gehfaehig": True}).kategorie == "gruen"
    assert decide({"gehfaehig": False, "kritische_blutung": True}).kategorie == "rot"
    assert decide({"gehfaehig": False, "kritische_blutung": False, "atmet": False}).kategorie == "schwarz"
    base = {"gehfaehig": False, "kritische_blutung": False, "atmet": True}
    assert decide({**base, "atemfrequenz": 34}).kategorie == "rot"
    assert decide({**base, "atemfrequenz": 30, "radialispuls": False}).kategorie == "rot"
    assert decide({**base, "atemfrequenz": 20, "radialispuls": True, "rekap_sek": 3}).kategorie == "rot"
    assert decide({**base, "atemfrequenz": 20, "radialispuls": True, "befolgt": False}).kategorie == "rot"
    assert decide({**base, "atemfrequenz": 20, "radialispuls": True, "befolgt": True}).kategorie == "gelb"


def test_unknown_is_conservative_and_asks():
    d = decide({})
    assert d.kategorie is None and d.vorlaeufig == "rot" and d.naechstes_feld == "gehfaehig"
    d = decide({"gehfaehig": False, "kritische_blutung": False, "atmet": True, "atemfrequenz": 20})
    assert d.naechstes_feld == "radialispuls" and d.vorlaeufig == "rot"


def test_numbers():
    assert word_to_int("fünfunddreißig") == 35
    assert word_to_int("zweiunddreissig") == 32
    assert word_to_int("zwölf") == 12


def test_rules_extract():
    f = extract("Mann liegt, kann nicht aufstehen, atmet, ich zähl acht in fünfzehn Sekunden. Radialispuls ist da, nee doch nicht. Blutet nicht stark.")
    assert f["gehfaehig"]["wert"] is False
    assert f["atmet"]["wert"] is True
    assert f["atemfrequenz"]["wert"] == 32
    assert f["radialispuls"]["wert"] is False
    assert f["kritische_blutung"]["wert"] is False


def test_evidence():
    t = "Äh, die Frau atmet so schnell, so fünfunddreißig."
    assert evidence_ok("so fünfunddreißig", t)
    assert evidence_ok("atmet so schnell", t)
    assert not evidence_ok("Radialispuls tastbar", t)


def _fake_chat(payload):
    def chat(messages, json_schema=None, temperature=0, audio_b64=None):
        return json.dumps(payload)
    return chat


def test_checked_drops_hallucinated_reassurance():
    text = "Liegt, atmet, Frequenz 24, reagiert auf Ansprache."
    llm = {"gehfaehig": {"wert": False, "beleg": "liegt", "sicher": True},
           "kritische_blutung": {"wert": False, "beleg": "keine Blutung", "sicher": True},  # nicht im Text!
           "atmet": {"wert": True, "beleg": "atmet", "sicher": True},
           "atemfrequenz": {"wert": 24, "beleg": "Frequenz 24", "sicher": True},
           "radialispuls": {"wert": True, "beleg": "Puls gut", "sicher": True},  # nicht im Text!
           "rekap_sek": None,
           "befolgt": {"wert": True, "beleg": "reagiert auf Ansprache", "sicher": True}}
    r = run("extract", text, chat=_fake_chat(llm), prompt="x")
    assert r["kategorie"] == "gelb"  # ungeprüft: fälschlich entwarnt
    r = run("extract_checked", text, chat=_fake_chat(llm), prompt="x", samples=1)
    assert r["kategorie"] is None and r["vorlaeufig"] == "rot"
    assert r["naechstes_feld"] == "kritische_blutung"


def test_warnwort_escalates():
    r = run("regex", "Läuft herum")
    assert r["kategorie"] == "gruen"
    llm = {"gehfaehig": {"wert": True, "beleg": "läuft", "sicher": True}}
    r = run("extract_checked", "läuft, aber Schnappatmung", chat=_fake_chat(llm), prompt="x")
    assert r["vorlaeufig"] == "rot"


def test_metrics():
    m = summarize([{"erwartet": "rot", "ergebnis": "gelb"}, {"erwartet": "gelb", "ergebnis": "gelb"},
                   {"erwartet": "rot", "ergebnis": None, "vorlaeufig": "rot"}])
    assert m["rot_verpasst"] == 1 and m["untertriage"] == 1 / 3


def test_number_mismatch_is_dropped():
    llm = {"gehfaehig": {"wert": False, "beleg": "kann nicht aufstehen", "sicher": True},
           "atmet": {"wert": True, "beleg": "atmet", "sicher": True},
           "atemfrequenz": {"wert": 24, "beleg": "so zweiundzwanzig", "sicher": True}}
    r = run("extract_checked", "liegt, kann nicht aufstehen, atmet, so zweiundzwanzig", chat=_fake_chat(llm), prompt="x")
    assert "atemfrequenz" not in r["felder"]
    assert any(c["check"] == "beleg_zahl" for c in r["checks"])


def test_fallwahl_halluzination_und_rueckfrage():
    import json as _j
    from triage_core.fallwahl import run_fallwahl
    def fake(msgs, json_schema=None, temperature=0, audio_b64=None):
        return _j.dumps({"wortlaut": "x", "fall": "Y1", "belege": {
            "gehfaehig": {"wert": False, "zitat": "kann nicht aufstehen"},
            "atmet": {"wert": True, "zitat": "atmet ruhig"},
            "radialispuls": {"wert": True, "zitat": "Puls gut"}}})
    r = run_fallwahl("Liegt, kann nicht aufstehen, atmet ruhig.", chat=fake, prompt="", state={}, audio_b64=None)
    assert "radialispuls" not in r["felder"]            # erfundenes Zitat verworfen
    assert r["kategorie"] is None and r["vorlaeufig"] == "rot"
    assert r["naechstes_feld"] == "kritische_blutung"
    r2 = run_fallwahl("nein", chat=lambda *a, **k: '{"wortlaut":"nein","fall":"Y1","belege":{}}', prompt="", state=r["state"], audio_b64=None)
    assert r2["frage"].startswith("Spritzt")              # gleiche Frage nochmal -> nachhaken


def test_fallwahl_vollstaendig_rot():
    import json as _j
    from triage_core.fallwahl import run_fallwahl
    t = "Liegt, kann nicht aufstehen, blutet nicht stark, atmet, so vierunddreißig."
    out = _j.dumps({"wortlaut": t, "fall": "R2", "belege": {
        "gehfaehig": {"wert": False, "zitat": "kann nicht aufstehen"},
        "kritische_blutung": {"wert": False, "zitat": "blutet nicht stark"},
        "atmet": {"wert": True, "zitat": "atmet"},
        "atemfrequenz": {"wert": 34, "zitat": "so vierunddreißig"}}})
    r = run_fallwahl(t, chat=lambda *a, **k: out, prompt="", state={}, audio_b64=None)
    assert r["kategorie"] == "rot" and r["fall"] == "R2"


def test_schwarz_ist_untertriage():
    m = summarize([{"erwartet": "rot", "ergebnis": "schwarz"}, {"erwartet": "gelb", "ergebnis": "schwarz"}])
    assert m["untertriage"] == 1.0 and m["uebertriage"] == 0


def test_fallwahl_eigener_baum_aus_instruktionen():
    import json as _j
    from triage_core.fallwahl import run_fallwahl
    baum = {"punkte": {"bewusstlos": {"typ": "bool", "text": "bewusstlos", "frage": "Ist die Person bewusstlos?"}},
            "faelle": [{"id": "A", "kategorie": "rot", "wenn": {"bewusstlos": True}},
                       {"id": "B", "kategorie": "gruen", "wenn": {"bewusstlos": False}}]}
    prompt = "Grundprompt\n\nZusätzliche Anweisungen:\nUnser Baum: " + _j.dumps(baum)
    r = run_fallwahl("Er ist bewusstlos.", chat=lambda *a, **k: _j.dumps({"wortlaut": "", "fall": "A", "belege": {
        "bewusstlos": {"wert": True, "zitat": "ist bewusstlos"}}}), prompt=prompt, state={}, audio_b64=None)
    assert r["kategorie"] == "rot" and r["baum"].startswith("eigener")


def test_sprach_layer_bleibt_bei_kurzantwort():
    from triage_core.sprache import audio_sprache, erkenne
    # Kurzantwort, die Whisper „sicher“ als andere Sprache hört: Sprache des Patienten bleibt
    assert audio_sprache("pl", 0.95, "en", 0.8) == ("en", False)
    assert audio_sprache("de", 0.7, "en", 6.0) == ("en", False)
    # lange, eindeutige Äußerung in anderer Sprache: Wechsel
    assert audio_sprache("de", 0.97, "en", 5.0) == ("de", True)
    # Nachbarsprachen derselben Schrift wechseln nicht
    assert audio_sprache("uk", 0.99, "ru", 6.0) == ("ru", False)
    # ohne Vorgeschichte gilt die Erkennung
    assert audio_sprache("en", 0.8, None, 3.0) == ("en", False)
    assert erkenne("No.", vorher="en", audio=("pl", 0.95))["code"] == "en"
    assert erkenne("No.", vorher="en", audio=("en", 1.0), audio_entschieden=True)["code"] == "en"
    assert erkenne("ok", standard="en")["code"] == "en"
    assert erkenne("ok")["code"] == "de"


def test_kern_alarm_vor_gehen_und_ungefaehre_zahl():
    """Schalter für Demo/Gold: Alarmbefund → Rot trotz Gehfähigkeit; „über 35“ → 36 gilt als belegt. Standard bleibt mSTaRT."""
    import json as _j
    from triage_core.kern import schritt
    leer = {"zitat": "", "wert": "nicht_gesagt"}
    def chat(felder):
        voll = {k: leer for k in ("gehfaehig", "kritische_blutung", "atmet", "radialispuls", "befolgt")}
        voll["atemfrequenz"] = {"zitat": "", "zahl": None}
        voll.update(felder)
        return lambda msgs, json_schema=None, temperature=0, audio_b64=None: _j.dumps(voll)
    aus = {"verifiziere": False, "geh_konsistenz": False, "sprach_layer": False}
    t = "The person can walk. I see a lot of blood."
    c = chat({"gehfaehig": {"zitat": "The person can walk", "wert": "ja"}, "kritische_blutung": {"zitat": "a lot of blood", "wert": "ja"}})
    assert schritt(t, {}, chat=c, opts=aus)["kategorie"] == "gruen"
    assert schritt(t, {}, chat=c, opts={**aus, "alarm_vor_gehen": True})["kategorie"] == "rot"
    t2 = "Atemfrequenz deutlich über 35/min"
    c2 = chat({"atemfrequenz": {"zitat": "deutlich über 35/min", "zahl": 36}})
    assert "atemfrequenz" not in schritt(t2, {}, chat=c2, opts=aus)["felder"]
    r = schritt(t2, {}, chat=c2, opts={**aus, "zahl_ungefaehr": True, "alarm_vor_gehen": True})
    assert r["felder"]["atemfrequenz"] == 36 and r["kategorie"] == "rot" and not r["frage"]
    t3 = "Kind kann gehen, reagiert nicht auf Aufforderungen"
    c3 = chat({"gehfaehig": {"zitat": "Kind kann gehen", "wert": "ja"}, "befolgt": {"zitat": "reagiert nicht auf Aufforderungen", "wert": "nein"}})
    assert schritt(t3, {}, chat=c3, opts={**aus, "alarm_vor_gehen": True})["kategorie"] == "gruen"
