"""Gesprochene Testsets / Trainingssatz auf Modal erzeugen (MP3, viele Sprachen, Störgeräusche).

Pro Fall werden vertont: der erste Satz (`text`) und die Antwort je Befund (`antworten[feld]`), alles mit derselben
Stimme (ein Sanitäter pro Fall). Sammelfragen im Test = Antwort-Clips aneinanderhängen (wie core/triage_core/sim_hard.py).

Je Clip zwei Fassungen:
  sauber/  nur Sprachausgabe (TTS), leicht variiertes Tempo
  laut/    + Einsatzgeräusch (ESC-50: Sirene, Hubschrauber, Feuer, Motor, Wind, Regen, Schritte, Hupe, Babyschreien)
           + Stimmengewirr (andere Clips desselben Sets) bei 0–15 dB SNR, teils mit Hall
Die Bedingung (Szene, SNR, Hall) ist pro Fall fest, damit ein Gespräch in sich stimmig klingt.

TTS: Piper (alle 12 Sprachen, mehrere Sprecher) und XTTS-v2 (de en pl it fr es pt tr ru ar; Lizenz CPML,
nur nicht-kommerziell – für Tests/Forschung ok). Persisch/Ukrainisch nur Piper.

Ablauf:
  modal run audio/vertonen.py::rauschen                 # ESC-50 einmal ins Volume
  modal run audio/vertonen.py --eingabe <cases.jsonl> --name hard-test [--xtts-anteil 0.4]
Ergebnis im Volume triage-audio unter /mp3/<name>/{sauber,laut}/<case_id>/<clip>.mp3 + /mp3/<name>/manifest.jsonl
"""
from __future__ import annotations

import hashlib
import io
import json
import random
from pathlib import Path

import modal

app = modal.App("triage-audio")
vol = modal.Volume.from_name("triage-audio", create_if_missing=True)
DATA = "/data"

piper_image = (
    modal.Image.debian_slim(python_version="3.12")
    .apt_install("ffmpeg")
    .pip_install("piper-tts==1.3.0", "huggingface_hub", "numpy")
)
xtts_image = (
    modal.Image.from_registry("nvidia/cuda:12.4.1-cudnn-runtime-ubuntu22.04", add_python="3.11")
    .apt_install("ffmpeg", "git")
    .pip_install("coqui-tts==0.26.0", "torch==2.5.1", "torchaudio==2.5.1", "transformers==4.49.0", "numpy<2", "click", "typer")
    .env({"COQUI_TOS_AGREED": "1", "TTS_HOME": "/data/xtts"})
)
mix_image = (
    modal.Image.debian_slim(python_version="3.12")
    .apt_install("ffmpeg")
    .pip_install("numpy", "scipy", "soundfile", "requests")
)

# Piper: Stimme -> Sprecherzahl (aus voices.json, nur medium/high)
PIPER = {
    "de": {"de_DE-thorsten-high": 1, "de_DE-kerstin-medium": 1, "de_DE-mls-medium": 236, "de_DE-thorsten_emotional-medium": 8},
    "en": {"en_US-libritts_r-medium": 904, "en_GB-vctk-medium": 109, "en_US-l2arctic-medium": 24, "en_GB-northern_english_male-medium": 1,
           "en_US-ryan-high": 1, "en_GB-cori-high": 1},
    "pl": {"pl_PL-bass-high": 1, "pl_PL-darkman-medium": 1, "pl_PL-gosia-medium": 1, "pl_PL-mc_speech-medium": 1},
    "it": {"it_IT-paola-medium": 1, "it_IT-serena-high": 1},
    "fr": {"fr_FR-mls-medium": 125, "fr_FR-siwis-medium": 1, "fr_FR-tom-medium": 1, "fr_FR-upmc-medium": 2},
    "es": {"es_ES-davefx-medium": 1, "es_ES-sharvard-medium": 2, "es_MX-ald-medium": 1, "es_MX-claude-high": 1, "es_AR-daniela-high": 1},
    "pt": {"pt_BR-cadu-medium": 1, "pt_BR-faber-medium": 1, "pt_BR-jeff-medium": 1, "pt_PT-tugão-medium": 1},
    "tr": {"tr_TR-dfki-medium": 1},
    "ru": {"ru_RU-denis-medium": 1, "ru_RU-dmitri-medium": 1, "ru_RU-irina-medium": 1, "ru_RU-ruslan-medium": 1},
    "uk": {"uk_UA-lada-medium": 1, "uk_UA-mykyta-high": 1, "uk_UA-oleksa-high": 1, "uk_UA-tetiana-high": 1, "uk_UA-ukrainian_tts-medium": 3},
    "ar": {"ar_JO-kareem-medium": 1, "ar_JO-clartts-medium": 1},
    "fa": {"fa_IR-amir-medium": 1, "fa_IR-ganji-medium": 1, "fa_IR-gyro-medium": 1, "fa_IR-reza_ibrahim-medium": 1},
}
XTTS_SPRACHEN = {"de", "en", "pl", "it", "fr", "es", "pt", "tr", "ru", "ar"}
SZENEN = {  # ESC-50-Kategorien je Einsatzszene
    "sirene": ["siren", "car_horn", "engine"],
    "hubschrauber": ["helicopter", "wind"],
    "feuer": ["crackling_fire", "wind"],
    "strasse": ["engine", "car_horn", "footsteps"],
    "unwetter": ["rain", "wind", "thunderstorm"],
    "menschen": ["crying_baby", "footsteps", "coughing"],
}
SNR_LAUT = [15, 10, 10, 5, 5, 0]
SR = 16000


def rng_fuer(*teile) -> random.Random:
    return random.Random(int(hashlib.sha256("|".join(map(str, teile)).encode()).hexdigest()[:12], 16))


# ------------------------------------------------------------------ Geräusche

@app.function(image=mix_image, volumes={DATA: vol}, timeout=1800)
def rauschen():
    """ESC-50 (CC BY-NC 3.0) laden und die Einsatz-Kategorien als 16-kHz-WAV ablegen."""
    import csv
    import subprocess
    import zipfile

    import requests

    ziel = Path(DATA) / "noise"
    if (ziel / "fertig").exists():
        return "schon da"
    zp = Path("/tmp/esc50.zip")
    with requests.get("https://github.com/karolpiczak/ESC-50/archive/refs/heads/master.zip", stream=True, timeout=600) as r:
        r.raise_for_status()
        with open(zp, "wb") as f:
            for c in r.iter_content(1 << 20):
                f.write(c)
    z = zipfile.ZipFile(zp)
    meta = list(csv.DictReader(io.TextIOWrapper(z.open("ESC-50-master/meta/esc50.csv"), encoding="utf-8")))
    gewollt = {k for v in SZENEN.values() for k in v}
    n = 0
    for m in meta:
        if m["category"] not in gewollt:
            continue
        out = ziel / m["category"] / m["filename"]
        out.parent.mkdir(parents=True, exist_ok=True)
        roh = z.read(f"ESC-50-master/audio/{m['filename']}")
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", "pipe:0", "-ac", "1", "-ar", str(SR), str(out)],
                       input=roh, check=True)
        n += 1
    (ziel / "fertig").write_text(str(n))
    vol.commit()
    return f"{n} Geräusch-Clips"


# ------------------------------------------------------------------ TTS

@app.cls(image=piper_image, volumes={DATA: vol}, cpu=4, memory=4096, timeout=3600, max_containers=12)
class Piper:
    @modal.enter()
    def start(self):
        self.stimmen = {}

    def _stimme(self, key: str):
        if key not in self.stimmen:
            from huggingface_hub import hf_hub_download
            from piper import PiperVoice
            lang, rest = key.split("-", 1)
            name, q = rest.rsplit("-", 1)
            pfad = f"{lang.split('_')[0]}/{lang}/{name}/{q}/{key}"
            onnx = hf_hub_download("rhasspy/piper-voices", pfad + ".onnx", cache_dir=f"{DATA}/piper")
            hf_hub_download("rhasspy/piper-voices", pfad + ".onnx.json", cache_dir=f"{DATA}/piper")
            self.stimmen[key] = PiperVoice.load(onnx)
        return self.stimmen[key]

    @modal.method()
    def sprich(self, auftraege: list[dict]) -> list[dict]:
        """auftraege: {pfad, text, stimme, sprecher, tempo} -> schreibt WAV (16 kHz) ins Volume."""
        import subprocess
        import wave

        from piper import SynthesisConfig
        out = []
        vol.reload()
        for a in auftraege:
            if (Path(DATA) / a["pfad"]).exists():  # schon vertont (Wiederholungslauf)
                out.append({"pfad": a["pfad"], "ok": True})
                continue
            try:
                v = self._stimme(a["stimme"])
                buf = io.BytesIO()
                with wave.open(buf, "wb") as w:
                    v.synthesize_wav(a["text"], w, syn_config=SynthesisConfig(
                        speaker_id=a.get("sprecher"), length_scale=a.get("tempo", 1.0), noise_scale=0.667, noise_w_scale=0.8))
                ziel = Path(DATA) / a["pfad"]
                ziel.parent.mkdir(parents=True, exist_ok=True)
                subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", "pipe:0", "-ac", "1", "-ar", str(SR), str(ziel)],
                               input=buf.getvalue(), check=True)
                out.append({"pfad": a["pfad"], "ok": True})
            except Exception as e:  # noqa: BLE001
                out.append({"pfad": a["pfad"], "ok": False, "fehler": str(e)[:200]})
        vol.commit()
        return out


@app.cls(image=xtts_image, volumes={DATA: vol}, gpu="L4", timeout=3600, max_containers=4, scaledown_window=120)
class XTTS:
    @modal.enter()
    def start(self):
        from TTS.api import TTS
        self.tts = TTS("tts_models/multilingual/multi-dataset/xtts_v2").to("cuda")
        self.sprecher = list(self.tts.speakers or [])

    @modal.method()
    def sprecherliste(self) -> list[str]:
        return self.sprecher

    @modal.method()
    def sprich(self, auftraege: list[dict]) -> list[dict]:
        import subprocess

        import numpy as np
        out = []
        vol.reload()
        for a in auftraege:
            if (Path(DATA) / a["pfad"]).exists():  # schon vertont (Wiederholungslauf)
                out.append({"pfad": a["pfad"], "ok": True})
                continue
            try:
                wav = np.asarray(self.tts.tts(text=a["text"], speaker=a["sprecher"], language=a["sprache"],
                                              speed=a.get("tempo", 1.0)), dtype=np.float32)
                pcm = (np.clip(wav, -1, 1) * 32767).astype("<i2").tobytes()
                ziel = Path(DATA) / a["pfad"]
                ziel.parent.mkdir(parents=True, exist_ok=True)
                subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "s16le", "-ar", "24000", "-ac", "1", "-i", "pipe:0",
                                "-ar", str(SR), str(ziel)], input=pcm, check=True)
                out.append({"pfad": a["pfad"], "ok": True})
            except Exception as e:  # noqa: BLE001
                out.append({"pfad": a["pfad"], "ok": False, "fehler": str(e)[:200]})
        vol.commit()
        return out


# ------------------------------------------------------------------ Mischen + MP3

def _lies(p: Path):
    import soundfile as sf
    x, sr = sf.read(str(p), dtype="float32")
    assert sr == SR, (p, sr)
    return x if x.ndim == 1 else x.mean(axis=1)


def _rms_sprache(x):
    import numpy as np
    rahmen = x[: len(x) // 320 * 320].reshape(-1, 320)
    e = np.sqrt((rahmen ** 2).mean(axis=1) + 1e-12)
    aktiv = e[e > 0.1 * e.max()] if len(e) else e
    return float(np.sqrt((aktiv ** 2).mean())) if len(aktiv) else 1e-4


def _hall(x, r: random.Random):
    import numpy as np
    from scipy.signal import fftconvolve
    t60 = r.uniform(0.25, 0.7)
    n = int(SR * t60)
    ir = np.random.default_rng(r.randrange(1 << 30)).standard_normal(n).astype(np.float32) * np.exp(-6.9 * np.arange(n) / n)
    ir[0] = 1.0
    y = fftconvolve(x, ir / np.abs(ir).sum() * 4)[: len(x)]
    return y / (np.abs(y).max() + 1e-9) * np.abs(x).max()


def _geraeusch(kategorien: list[str], laenge: int, r: random.Random, babble: list[Path]):
    import numpy as np
    ges = np.zeros(laenge, np.float32)
    for kat in kategorien:
        dateien = sorted((Path(DATA) / "noise" / kat).glob("*.wav"))
        if not dateien:
            continue
        spur = np.concatenate([_lies(r.choice(dateien)) for _ in range(laenge // (5 * SR) + 2)])
        start = r.randrange(0, max(1, len(spur) - laenge))
        s = spur[start:start + laenge]
        ges += s / (np.sqrt((s ** 2).mean()) + 1e-6) * r.uniform(0.4, 1.0)
    if babble:  # Stimmengewirr: 3–5 andere Sprecher leise darüber
        for p in r.sample(babble, k=min(len(babble), r.randint(3, 5))):
            b = _lies(p)
            b = np.tile(b, laenge // max(1, len(b)) + 1)[:laenge]
            ges += np.roll(b, r.randrange(laenge)) / (np.sqrt((b ** 2).mean()) + 1e-6) * r.uniform(0.3, 0.6)
    return ges / (np.sqrt((ges ** 2).mean()) + 1e-6)


def _mp3(x, ziel: Path):
    import subprocess

    import numpy as np
    ziel.parent.mkdir(parents=True, exist_ok=True)
    pcm = (np.clip(x, -1, 1) * 32767).astype("<i2").tobytes()
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "s16le", "-ar", str(SR), "-ac", "1", "-i", "pipe:0",
                    "-codec:a", "libmp3lame", "-b:a", "48k", str(ziel)], input=pcm, check=True)


@app.function(image=mix_image, volumes={DATA: vol}, cpu=2, memory=4096, timeout=3600, max_containers=16)
def mischen(faelle: list[dict], name: str, babble_pool: list[str]) -> list[dict]:
    """faelle: {id, clips: {clip: wav-pfad}} -> MP3 sauber + laut, gibt Manifest-Zeilen zurück."""
    import numpy as np
    vol.reload()
    babble = [Path(DATA) / p for p in babble_pool]
    out = []
    for f in faelle:
        r = rng_fuer(name, f["id"], "mix")
        szene = r.choice(list(SZENEN))
        snr = r.choice(SNR_LAUT)
        hall = r.random() < 0.4
        eigen = {str(Path(DATA) / p) for p in f["clips"].values()}
        pool = [b for b in babble if str(b) not in eigen]
        for clip, wpfad in f["clips"].items():
            src = Path(DATA) / wpfad
            if not src.exists():
                continue
            x = _lies(src)
            x = np.concatenate([np.zeros(int(SR * r.uniform(0.15, 0.5)), np.float32), x,
                                np.zeros(int(SR * r.uniform(0.2, 0.6)), np.float32)])
            x = x / (np.abs(x).max() + 1e-9) * 0.8
            _mp3(x, Path(DATA) / "mp3" / name / "sauber" / f["id"] / f"{clip}.mp3")
            y = _hall(x, r) if hall else x
            n = _geraeusch(SZENEN[szene], len(y), r, pool) * _rms_sprache(y) / (10 ** (snr / 20))
            z = y + n
            z = z / (np.abs(z).max() + 1e-9) * 0.9
            _mp3(z, Path(DATA) / "mp3" / name / "laut" / f["id"] / f"{clip}.mp3")
        out.append({"id": f["id"], "szene": szene, "snr_db": snr, "hall": hall})
    vol.commit()
    return out


# ------------------------------------------------------------------ Steuerung

def plane(faelle: list[dict], name: str, xtts_anteil: float, xtts_sprecher: list[str]) -> list[dict]:
    """Je Fall Stimme + Tempo festlegen und die TTS-Aufträge erzeugen."""
    plan = []
    for c in faelle:
        sp = c["sprache"]
        r = rng_fuer(name, c["id"], "stimme")
        tempo = round(r.uniform(0.9, 1.15), 2)
        if sp in XTTS_SPRACHEN and xtts_sprecher and r.random() < xtts_anteil:
            stimme = {"engine": "xtts", "sprecher": r.choice(xtts_sprecher), "tempo": round(r.uniform(0.95, 1.15), 2)}
        else:
            key = r.choice(list(PIPER[sp]))
            stimme = {"engine": "piper", "stimme": key, "sprecher": r.randrange(PIPER[sp][key]) if PIPER[sp][key] > 1 else None,
                      "tempo": round(1 / tempo, 3)}  # Piper: length_scale < 1 = schneller
        texte = {"erster_satz": c["text"], **{f"antwort_{k}": v for k, v in (c.get("antworten") or {}).items() if v}}
        plan.append({"fall": c, "stimme": stimme,
                     "clips": {k: f"wav/{name}/{c['id']}/{k}.wav" for k in texte}, "texte": texte})
    return plan


@app.local_entrypoint()
def main(eingabe: str, name: str, xtts_anteil: float = 0.4, limit: int = 0):
    faelle = [json.loads(l) for l in open(eingabe, encoding="utf-8") if l.strip()]
    if limit:
        faelle = faelle[:limit]
    print(rauschen.remote())
    xs = []
    if xtts_anteil > 0:
        try:
            xs = XTTS().sprecherliste.remote()
            print(f"XTTS: {len(xs)} Sprecher")
        except Exception as e:  # noqa: BLE001
            print("XTTS nicht verfügbar, nur Piper:", str(e)[:300])
    plan = plane(faelle, name, xtts_anteil, xs)

    piper_auf, xtts_auf = [], []
    for p in plan:
        s = p["stimme"]
        for k, t in p["texte"].items():
            a = {"pfad": p["clips"][k], "text": t, "tempo": s["tempo"], "sprecher": s.get("sprecher")}
            if s["engine"] == "xtts":
                xtts_auf.append({**a, "sprache": p["fall"]["sprache"]})
            else:
                piper_auf.append({**a, "stimme": s["stimme"]})
    # Piper-Aufträge nach Stimme gruppieren (Modell nur einmal je Container laden)
    piper_auf.sort(key=lambda a: a["stimme"])
    pakete = [piper_auf[i:i + 60] for i in range(0, len(piper_auf), 60)]
    xpakete = [xtts_auf[i:i + 40] for i in range(0, len(xtts_auf), 40)]
    print(f"{len(plan)} Fälle, {len(piper_auf)} Piper-Clips, {len(xtts_auf)} XTTS-Clips")
    fehler = []
    calls = []
    if xpakete:
        calls.append(("xtts", XTTS().sprich.map(xpakete, return_exceptions=True)))
    calls.append(("piper", Piper().sprich.map(pakete, return_exceptions=True)))
    for art, it in calls:
        for res in it:
            if isinstance(res, Exception):
                fehler.append({"art": art, "fehler": str(res)[:300]})
                continue
            fehler += [{"art": art, **x} for x in res if not x["ok"]]
    print(f"TTS-Fehler: {len(fehler)}", fehler[:5])
    bad = {f["pfad"] for f in fehler if "pfad" in f}

    babble = [p["clips"]["erster_satz"] for p in plan if p["clips"]["erster_satz"] not in bad]
    babble = random.Random(0).sample(babble, k=min(300, len(babble)))
    jobs = [{"id": p["fall"]["id"], "clips": {k: v for k, v in p["clips"].items() if v not in bad}} for p in plan]
    misch = {}
    for res in mischen.map([jobs[i:i + 25] for i in range(0, len(jobs), 25)], kwargs={"name": name, "babble_pool": babble}):
        misch.update({m["id"]: m for m in res})

    manifest = []
    for p in plan:
        c, m = p["fall"], misch.get(p["fall"]["id"], {})
        manifest.append({
            "id": c["id"], "familie": c.get("familie"), "sprache": c["sprache"], "expected_category": c.get("expected_category"),
            "expected_fields": c.get("expected_fields"), "reveal": c.get("reveal"), "texte": p["texte"],
            "stimme": p["stimme"], "laut": {"szene": m.get("szene"), "snr_db": m.get("snr_db"), "hall": m.get("hall")},
            "clips": {k: {"sauber": f"{name}/sauber/{c['id']}/{k}.mp3", "laut": f"{name}/laut/{c['id']}/{k}.mp3"}
                      for k, v in p["clips"].items() if v not in bad},
        })
    lokal = Path(__file__).resolve().parent / "manifeste" / f"{name}.jsonl"
    lokal.parent.mkdir(exist_ok=True)
    lokal.write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in manifest), encoding="utf-8")
    with vol.batch_upload(force=True) as b:
        b.put_file(str(lokal), f"/mp3/{name}/manifest.jsonl")
    print(f"fertig: {len(manifest)} Fälle -> Volume triage-audio:/mp3/{name}/, Manifest {lokal}")


# ------------------------------------------------------------------ Ins Lab (Supabase) hochladen

lab_image = modal.Image.debian_slim(python_version="3.12").pip_install("supabase")
BETT_NAME = {"sauber": "sauber", "laut": "mit Störgeräuschen"}


@app.function(image=lab_image, volumes={DATA: vol}, secrets=[modal.Secret.from_name("triage-lab")], timeout=3600)
def hochladen(name: str, titel: str, protokoll: str = "mstart2025") -> list[str]:
    """Manifest /mp3/<name> als zwei Lab-Testsets anlegen: „<titel> · gesprochen, sauber“ und „… mit Störgeräuschen“.
    MP3s -> Storage-Bucket audio (tts/<name>/<bett>/<fall>/<clip>.mp3); erster Satz = recording, Antworten in
    cases.meta.antworten_audio (der Lab-Testlauf hängt sie bei Sammelfragen aneinander)."""
    import os
    import threading
    import time
    from concurrent.futures import ThreadPoolExecutor

    from supabase import create_client
    vol.reload()
    sb = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_SERVICE_KEY"])
    zeilen = [json.loads(l) for l in (Path(DATA) / "mp3" / name / "manifest.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    angelegt = []
    for bett in ("sauber", "laut"):
        setname = f"{titel} · gesprochen, {BETT_NAME[bett]} ({len(zeilen)})"
        alt = sb.table("testsets").select("id").eq("name", setname).execute().data
        if alt:  # neu aufbauen
            sb.table("testsets").delete().eq("id", alt[0]["id"]).execute()
        beschr = (f"Vertont mit Piper/XTTS (eine Stimme pro Fall). Erster Satz als Aufnahme, Antworten je Befund als "
                  f"Audio-Clips (Sammelfrage = Clips aneinander). {'Ohne Geräusch.' if bett == 'sauber' else 'Einsatzgeräusche (ESC-50) + Stimmengewirr, 0–15 dB SNR, teils Hall; Bedingung pro Fall in cases.meta.laut.'} Quelle: {name}.")
        ts = sb.table("testsets").insert({"name": setname, "description": beschr, "protokoll": protokoll}).execute().data[0]

        lokal = threading.local()

        def client():
            if not hasattr(lokal, "sb"):
                lokal.sb = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_SERVICE_KEY"])
            return lokal.sb

        def nochmal(f, versuche=4):
            for i in range(versuche):
                try:
                    return f()
                except Exception:  # noqa: BLE001
                    if i == versuche - 1:
                        raise
                    lokal.__dict__.pop("sb", None)
                    time.sleep(1.5 * (i + 1))

        def lade_hoch(z, _bett=bett, _ts=ts):
            sb = client()
            pfade = {}
            for clip, p in z["clips"].items():
                quelle = Path(DATA) / "mp3" / p[_bett]
                if not quelle.exists():
                    continue
                ziel = f"tts/{p[_bett]}"
                daten = quelle.read_bytes()
                nochmal(lambda: client().storage.from_("audio").upload(ziel, daten, {"content-type": "audio/mpeg", "upsert": "true"}))
                pfade[clip] = ziel
            if "erster_satz" not in pfade:
                return None
            antworten = {k.removeprefix("antwort_"): v for k, v in z["texte"].items() if k.startswith("antwort_")}
            meta = {"id": z["id"], "familie": z.get("familie"), "sprache": z["sprache"], "reveal": z.get("reveal"),
                    "antworten": antworten, "stimme": z["stimme"], "laut": z["laut"] if _bett == "laut" else None,
                    "antworten_audio": {k.removeprefix("antwort_"): v for k, v in pfade.items() if k.startswith("antwort_")}}
            c = nochmal(lambda: client().table("cases").insert({
                "testset_id": _ts["id"], "text": z["texte"]["erster_satz"], "expected_category": z["expected_category"],
                "expected_fields": z["expected_fields"], "source": f"{z['id']} · {name} (gesprochen, {_bett})",
                "tags": [z["sprache"], z.get("familie") or z["id"], name, "gesprochen", _bett], "meta": meta}).execute().data[0])
            laut = z["laut"]
            nochmal(lambda: client().table("recordings").insert({"case_id": c["id"], "audio_path": pfade["erster_satz"],
                    "noise": "none" if _bett == "sauber" else f"{laut['szene']} {laut['snr_db']} dB{' + Hall' if laut['hall'] else ''}"}).execute())
            return c["id"]

        with ThreadPoolExecutor(8) as ex:
            n = sum(1 for x in ex.map(lade_hoch, zeilen) if x)
        angelegt.append(f"{setname}: {n} Fälle")
    return angelegt


@app.local_entrypoint()
def ins_lab(name: str, titel: str):
    for z in hochladen.remote(name, titel):
        print(z)
