"""Vergleich der Spracherkennung auf den gesprochenen Testsets (Volume triage-audio).

Frage: Welches Modell und welcher Ablauf liefert den besten Text – und woher kommt die Sprache am sichersten?

Modelle:  faster-whisper large-v3-turbo (läuft produktiv) und large-v3 als Obergrenze; mit --modelle small,medium
          auch die kleineren. Maßstab ist, was auf einem iPhone 17 Pro läuft (WhisperKit: small, large-v3-turbo).
Abläufe je Clip:
  erkennen  Sprache aus dem Audio bestimmen (2 Segmente), dann in ihr transkribieren      = bisheriger Ablauf
  auto      ein Durchgang ohne Sprachvorgabe; die Sprache wird danach aus dem TEXT bestimmt (lingua)
  fest      Sprache ist vorab bekannt (gewählt bzw. vom Patienten übernommen)
Clips: erster Satz (lang) und zwei Antworten (kurz), jeweils sauber und mit Einsatzgeräusch.

  modal run audio/stt_test.py [--je-sprache 8] [--aus ergebnis.json] [--modelle small,medium]
"""
import json
import random
import re
import unicodedata
from collections import defaultdict
from pathlib import Path

import modal

ROOT = Path(__file__).resolve().parent.parent
app = modal.App("triage-stt-test")
audio_vol = modal.Volume.from_name("triage-audio")
models_vol = modal.Volume.from_name("triage-models", create_if_missing=True)

image = (
    modal.Image.from_registry("nvidia/cuda:12.4.1-cudnn-runtime-ubuntu22.04", add_python="3.12")
    .apt_install("ffmpeg")
    .pip_install("faster-whisper", "huggingface_hub[hf_transfer]", "lingua-language-detector")
    .env({"HF_HUB_ENABLE_HF_TRANSFER": "1"})
    .add_local_dir(ROOT / "core" / "triage_core", "/root/core/triage_core")
)

MODELLE = ["large-v3-turbo", "large-v3"]
APP_SPRACHEN = ["de", "en", "pl", "it", "fr", "es", "pt", "tr", "ru", "uk", "ar", "fa"]
ERLAUBT = {"de", "en", "pl", "it", "fr", "es", "pt", "tr", "ru", "uk", "ar", "fa", "nl", "ro", "cs", "sk", "hr", "sl", "bs",
           "sr", "sq", "bg", "el", "sv", "da", "no", "fi", "hu", "lt", "lv", "et", "he", "hi", "ur", "vi", "zh", "ja", "ko", "so"}
VOCAB = ("Sichtung, mSTaRT, Atemfrequenz, AF, Radialispuls, Rekapillarisierung, Rekap, Schnappatmung, "
         "gehfähig, ansprechbar, Blutung, spritzt, Oberschenkel, pro Minute")
VOCAB_EN = ("Triage, mSTaRT, respiratory rate, breaths per minute, radial pulse, capillary refill, agonal breathing, "
            "can walk, follows commands, bleeding, spurting, thigh, wrist")
CLIPS = ["erster_satz", "antwort_atemfrequenz", "antwort_gehfaehig"]


@app.cls(image=image, gpu="L4", volumes={"/data": audio_vol, "/models": models_vol}, timeout=3600, max_containers=2)
class STT:
    modell: str = modal.parameter()

    @modal.enter()
    def load(self):
        import sys
        from faster_whisper import WhisperModel
        sys.path.insert(0, "/root/core")
        self.model = WhisperModel(self.modell, device="cuda", compute_type="float16", download_root="/models/whisper")

    @modal.method()
    def lauf(self, clips: list[dict]) -> list[dict]:
        import time
        import subprocess
        import numpy as np
        from triage_core.sprache import text_sprache

        def prompt(s):
            return VOCAB if s == "de" else VOCAB_EN if s == "en" else None

        def text(pcm, sprache):
            t0 = time.perf_counter()
            segs, info = self.model.transcribe(pcm, language=sprache, vad_filter=True, initial_prompt=prompt(sprache) if sprache else None)
            t = " ".join(s.text.strip() for s in segs)
            return t, info, time.perf_counter() - t0

        out = []
        for c in clips:
            r = {**c, "modell": self.modell}
            try:
                roh_pcm = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", "/data/mp3/" + c["pfad"], "-ac", "1", "-ar", "16000",
                                          "-f", "s16le", "pipe:1"], capture_output=True, check=True).stdout  # wie _to_wav im Backend
                pcm = np.frombuffer(roh_pcm, dtype=np.int16).astype(np.float32) / 32768.0
                r["sek"] = round(len(pcm) / 16000, 2)
                # erkennen: wie bisher produktiv
                t0 = time.perf_counter()
                sp, p, alle = self.model.detect_language(pcm, vad_filter=True, language_detection_segments=2)
                roh = sp
                if alle and sp not in ERLAUBT:
                    kand = [(l, q) for l, q in alle if l in ERLAUBT]
                    if kand:
                        sp, p = max(kand, key=lambda x: x[1])
                t_det = time.perf_counter() - t0
                app12 = sorted(((l, q) for l, q in (alle or []) if l in APP_SPRACHEN), key=lambda x: -x[1])
                r["erkennen_sprache"], r["erkennen_p"], r["erkennen_roh"] = sp, round(float(p), 3), roh
                r["erkennen_app12"] = app12[0][0] if app12 else sp
                t, _, dt = text(pcm, sp)
                r["erkennen_text"], r["erkennen_s"] = t, round(t_det + dt, 3)
                # auto: ein Durchgang, Sprache danach aus dem Text
                t, info, dt = text(pcm, None)
                r["auto_text"], r["auto_s"], r["auto_sprache_whisper"] = t, round(dt, 3), info.language
                ts, tp = text_sprache(t)
                r["auto_sprache_text"], r["auto_sprache_text_p"] = ts, round(float(tp), 3)
                # fest: Sprache vorab bekannt
                t, _, dt = text(pcm, c["sprache"])
                r["fest_text"], r["fest_s"] = t, round(dt, 3)
            except Exception as e:  # noqa: BLE001
                r["fehler"] = str(e)[:300]
            out.append(r)
        return out


# ---------------------------------------------------------------- Auswertung (lokal)

def _norm(s: str) -> str:
    s = unicodedata.normalize("NFKC", s or "").lower()
    s = "".join(ch for ch in unicodedata.normalize("NFD", s) if unicodedata.category(ch) != "Mn" or ch in "̈")
    s = unicodedata.normalize("NFC", s)
    s = re.sub(r"[^\w\s]", " ", s, flags=re.UNICODE).replace("_", " ")
    return re.sub(r"\s+", " ", s).strip()


def _dist(a, b) -> int:
    prev = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        cur = [i]
        for j, y in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (x != y)))
        prev = cur
    return prev[-1]


def fehlerrate(ref: str, hyp: str) -> tuple[float, float]:
    """(Wortfehlerrate, Zeichenfehlerrate), jeweils auf 1 begrenzt."""
    r, h = _norm(ref), _norm(hyp)
    rw, hw = r.split(), h.split()
    wer = _dist(rw, hw) / max(1, len(rw))
    cer = _dist(r.replace(" ", ""), h.replace(" ", "")) / max(1, len(r.replace(" ", "")))
    return min(1.0, wer), min(1.0, cer)


@app.local_entrypoint()
def main(je_sprache: int = 8, aus: str = "stt_ergebnis.json", modelle: str = ""):
    global MODELLE
    if modelle:
        MODELLE = [m.strip() for m in modelle.split(",") if m.strip()]
    rnd = random.Random(7)
    je = defaultdict(list)
    for name in ["hard-test", "hard2-test"]:
        for z in (ROOT / "audio" / "manifeste" / f"{name}.jsonl").read_text(encoding="utf-8").splitlines():
            f = json.loads(z)
            je[f["sprache"]].append(f)
    clips = []
    for sp, faelle in sorted(je.items()):
        rnd.shuffle(faelle)
        for f in faelle[:je_sprache]:
            for k in CLIPS:
                if k not in f["clips"] or k not in f["texte"]:
                    continue
                for art in ("sauber", "laut"):
                    clips.append({"id": f["id"], "sprache": sp, "clip": "lang" if k == "erster_satz" else "kurz", "art": art,
                                  "pfad": f["clips"][k][art], "ref": f["texte"][k], "engine": f["stimme"]["engine"],
                                  "snr": f["laut"].get("snr_db") if art == "laut" else None})
    print(f"{len(clips)} Clips, {len(je)} Sprachen")
    teile = [clips[i:i + 24] for i in range(0, len(clips), 24)]
    erg = []
    for m in MODELLE:
        for teil in STT(modell=m).lauf.map(teile):
            erg.extend(teil)
        print(m, "fertig")
    for r in erg:
        for a in ("erkennen", "auto", "fest"):
            if f"{a}_text" in r:
                r[f"{a}_wer"], r[f"{a}_cer"] = fehlerrate(r["ref"], r[f"{a}_text"])
    Path(aus).write_text(json.dumps(erg, ensure_ascii=False, indent=1), encoding="utf-8")
    print("gespeichert:", aus, "| Fehler:", sum(1 for r in erg if "fehler" in r))

    def mittel(xs):
        xs = list(xs)
        return sum(xs) / len(xs) if xs else float("nan")

    ok = [r for r in erg if "fehler" not in r]
    print("\nWortfehlerrate (Zeichenfehlerrate) in % – niedriger ist besser")
    print(f"{'Modell':16}{'Gruppe':16}{'n':>5}{'erkennen':>16}{'auto':>16}{'fest':>16}")
    for m in MODELLE:
        for name, filt in [("alle", lambda r: True), ("lang sauber", lambda r: r["clip"] == "lang" and r["art"] == "sauber"),
                           ("lang laut", lambda r: r["clip"] == "lang" and r["art"] == "laut"),
                           ("kurz sauber", lambda r: r["clip"] == "kurz" and r["art"] == "sauber"),
                           ("kurz laut", lambda r: r["clip"] == "kurz" and r["art"] == "laut")]:
            g = [r for r in ok if r["modell"] == m and filt(r)]
            z = "".join(f"{100 * mittel(r[a + '_wer'] for r in g):9.1f} ({100 * mittel(r[a + '_cer'] for r in g):4.1f})" for a in ("erkennen", "auto", "fest"))
            print(f"{m:16}{name:16}{len(g):5}{z}")
    print("\nSprache richtig in %")
    print(f"{'Modell':16}{'Gruppe':14}{'n':>5}{'Audio(2 Seg.)':>15}{'Audio, nur 12':>15}{'Whisper auto':>14}{'aus Text':>10}{'Text: keine':>13}")
    for m in MODELLE:
        for name, filt in [("alle", lambda r: True), ("lang", lambda r: r["clip"] == "lang"), ("kurz", lambda r: r["clip"] == "kurz"),
                           ("laut", lambda r: r["art"] == "laut")]:
            g = [r for r in ok if r["modell"] == m and filt(r)]
            q = lambda k: 100 * mittel(r[k] == r["sprache"] for r in g)  # noqa: E731
            print(f"{m:16}{name:14}{len(g):5}{q('erkennen_sprache'):15.1f}{q('erkennen_app12'):15.1f}{q('auto_sprache_whisper'):14.1f}{q('auto_sprache_text'):10.1f}"
                  f"{100 * mittel(r['auto_sprache_text'] is None for r in g):13.1f}")
    print("\nWortfehlerrate je Sprache in % (alle Clips)")
    print(f"{'Sprache':9}" + "".join(f"{m[-8:] + ' ' + a:>20}" for m in MODELLE for a in ("erkennen", "fest")))
    for sp in sorted(je):
        print(f"{sp:9}" + "".join(f"{100 * mittel(r[a + '_wer'] for r in ok if r['modell'] == m and r['sprache'] == sp):20.1f}" for m in MODELLE for a in ("erkennen", "fest")))
    print("\nSekunden je Clip (Mittel)")
    for m in MODELLE:
        g = [r for r in ok if r["modell"] == m]
        print(f"{m:16} erkennen {mittel(r['erkennen_s'] for r in g):.2f}  auto {mittel(r['auto_s'] for r in g):.2f}  fest {mittel(r['fest_s'] for r in g):.2f}  (Clip {mittel(r['sek'] for r in g):.1f} s)")
