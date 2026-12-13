"""Triage-Lab Backend auf Modal.

- Beliebige Hugging-Face-Modelle über vLLM (Kurzname, Repo-ID oder Link).
  Die GPU wird nach Modellgröße gewählt (billigste, die passt) oder fest vorgegeben.
- Alle GPU-Container schalten sich nach IDLE Sekunden ohne Anfrage ab.
- Spracherkennung: faster-whisper (large-v3-turbo), Sprache automatisch erkannt (Fachwort-Prompt nur bei Deutsch).
- Die Web-App spricht nur mit `api` (Bearer TRIAGE_API_KEY).

Secrets in Modal:
  huggingface: HF_TOKEN
  triage-lab:  TRIAGE_API_KEY, SUPABASE_URL, SUPABASE_SERVICE_KEY
Deploy:  modal deploy modal_app/app.py
"""

import base64
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import modal

ROOT = Path(__file__).resolve().parents[1]
IDLE = 300

app = modal.App("triage-lab")
models_vol = modal.Volume.from_name("triage-models", create_if_missing=True)
secrets = [modal.Secret.from_name("huggingface"), modal.Secret.from_name("triage-lab")]

ALIASES = {
    "medgemma-e4b": "google/medgemma-2-E4B-it",
    "medgemma-26b": "google/medgemma-2-26B-A4B-it",
    "qwen3.5-2b": "Qwen/Qwen3.5-2B",
    "qwen3.5-0.8b": "Qwen/Qwen3.5-0.8B",
    "qwen3.5-4b": "Qwen/Qwen3.5-4B",
    "gemma-4-e4b": "google/gemma-4-E4B-it",
    "gemma-4-e2b": "google/gemma-4-E2B-it",
}
# (Modal-GPU, Speicher GB, $/h grob)
TIERS = [("L4", 24, 0.80), ("L40S", 48, 1.95), ("A100-80GB", 80, 2.50), ("H100", 80, 3.95)]
PRICE = {t[0]: t[2] for t in TIERS} | {"whisper": 0.80}

vllm_image = (
    modal.Image.debian_slim(python_version="3.12")
    .pip_install("vllm[audio]", "huggingface_hub[hf_transfer]", "requests")
    .env({"HF_HUB_ENABLE_HF_TRANSFER": "1", "HF_HOME": "/models/hf"})
)
whisper_image = (  # CUDA-12-Basis: ctranslate2 braucht libcublas.so.12 + cuDNN 9 (debian_slim hat sie nicht)
    modal.Image.from_registry("nvidia/cuda:12.4.1-cudnn-runtime-ubuntu22.04", add_python="3.12")
    .apt_install("ffmpeg")
    .pip_install("faster-whisper", "huggingface_hub[hf_transfer]")
    .env({"HF_HUB_ENABLE_HF_TRANSFER": "1"})
)
api_image = (
    modal.Image.debian_slim(python_version="3.12")
    .apt_install("ffmpeg")
    .pip_install("fastapi[standard]", "requests", "supabase", "lingua-language-detector")
    .add_local_dir(ROOT / "knowledge", "/root/knowledge")
    .add_local_dir(ROOT / "core" / "triage_core", "/root/core/triage_core")
)


# ---------------------------------------------------------------- Modelle

class _VLLMBase:
    model_id: str = modal.parameter()

    @modal.enter()
    def start(self):
        import requests
        self.proc = subprocess.Popen([
            "vllm", "serve", self.model_id, "--host", "127.0.0.1", "--port", "8000",
            "--max-model-len", "8192", "--gpu-memory-utilization", "0.90", "--trust-remote-code",
            "--max-num-seqs", "48"])  # ohne --enforce-eager: CUDA-Graphs, deutlich schnellere Antworten
        for _ in range(1500):
            if self.proc.poll() is not None:
                raise RuntimeError(f"vLLM beendet (Code {self.proc.returncode}) – Modell evtl. nicht unterstützt")
            try:
                if requests.get("http://127.0.0.1:8000/health", timeout=2).status_code == 200:
                    models_vol.commit()
                    return
            except Exception:  # noqa: BLE001
                pass
            time.sleep(1)
        raise RuntimeError("vLLM startet nicht rechtzeitig")

    @modal.method()
    def chat(self, payload: dict) -> dict:
        import requests
        t0 = time.perf_counter()
        r = requests.post("http://127.0.0.1:8000/v1/chat/completions",
                          json={**payload, "model": self.model_id}, timeout=300)
        if r.status_code >= 400:
            raise RuntimeError(r.text[:800])
        out = r.json()
        out["_gpu_s"] = time.perf_counter() - t0
        return out

    @modal.exit()
    def stop(self):
        self.proc.terminate()


_common = dict(image=vllm_image, volumes={"/models": models_vol}, secrets=secrets,
               scaledown_window=IDLE, timeout=1800, max_containers=3)


@app.cls(gpu="L4", **_common)
@modal.concurrent(max_inputs=32)
class LLM_L4(_VLLMBase):
    pass


@app.cls(gpu="L40S", **_common)
@modal.concurrent(max_inputs=32)
class LLM_L40S(_VLLMBase):
    pass


@app.cls(gpu="A100-80GB", **_common)
@modal.concurrent(max_inputs=32)
class LLM_A100(_VLLMBase):
    pass


@app.cls(gpu="H100", **_common)
@modal.concurrent(max_inputs=32)
class LLM_H100(_VLLMBase):
    pass


TIER_CLS = {"L4": LLM_L4, "L40S": LLM_L40S, "A100-80GB": LLM_A100, "H100": LLM_H100}

AUDIO_MIN = 0.6  # wie core/triage_core/sprache.py
WECHSEL_MIN, WECHSEL_SEK = 0.9, 2.5  # Sprach-Layer: Sprache des Patienten bleibt, außer eine längere Äußerung ist eindeutig anders
_FAMILIE = {"ar": "arab", "fa": "arab", "ru": "kyr", "uk": "kyr"}
ERLAUBT = {"de", "en", "pl", "it", "fr", "es", "pt", "tr", "ru", "uk", "ar", "fa", "nl", "ro", "cs", "sk", "hr", "sl", "bs",
           "sr", "sq", "bg", "el", "sv", "da", "no", "fi", "hu", "lt", "lv", "et", "he", "hi", "ur", "vi", "zh", "ja", "ko", "so"}
VOCAB = ("Sichtung, mSTaRT, Atemfrequenz, AF, Radialispuls, Rekapillarisierung, Rekap, Schnappatmung, "
         "gehfähig, ansprechbar, Blutung, spritzt, Oberschenkel, pro Minute")
VOCAB_EN = ("Triage, mSTaRT, respiratory rate, breaths per minute, radial pulse, capillary refill, agonal breathing, "
            "can walk, follows commands, bleeding, spurting, thigh, wrist")
# Warmhalten: bis wann welche Maschine laufen soll (gemeinsamer Stand für An/Aus auf der Lab-Website).
warm_stand = modal.Dict.from_name("triage-lab-warm", create_if_missing=True)


@app.cls(image=whisper_image, gpu="L4", volumes={"/models": models_vol}, scaledown_window=IDLE, timeout=600)
@modal.concurrent(max_inputs=4)
class Whisper:
    @modal.enter()
    def load(self):
        from faster_whisper import WhisperModel
        self.model = WhisperModel("large-v3-turbo", device="cuda", compute_type="float16",
                                  download_root="/models/whisper")

    @modal.method()
    def transcribe(self, wav: bytes, vocab: str = VOCAB, hint: str | None = None, fest: str | None = None) -> dict:
        """Erst Sprache erkennen (nur aus dem Audio), dann in dieser Sprache transkribieren.
        hint = Sprache der vorigen Äußerung; gilt, wenn das Audio unsicher ist (Kurzantworten wie „tak“).
        fest = vorab gewählte Sprache: keine Erkennung, es wird direkt in ihr transkribiert."""
        t0 = time.perf_counter()
        import numpy as np
        pcm = np.frombuffer(wav[44:], dtype=np.int16).astype(np.float32) / 32768.0  # 16 kHz mono aus _to_wav
        if fest in ERLAUBT:
            segs, _ = self.model.transcribe(pcm, language=fest, vad_filter=True,
                                            initial_prompt=vocab if fest == "de" else VOCAB_EN if fest == "en" else None)
            return {"text": " ".join(s.text.strip() for s in segs), "sprache": fest, "sprache_audio": fest,
                    "sprache_p": 1.0, "_gpu_s": time.perf_counter() - t0}
        sprache, p, alle = None, 0.0, []
        try:
            sprache, p, alle = self.model.detect_language(pcm, vad_filter=True, language_detection_segments=2)
        except Exception:  # noqa: BLE001  (ältere faster-whisper-Version / zu kurz)
            try:
                _, info = self.model.transcribe(pcm, vad_filter=True)
                sprache, p, alle = info.language, info.language_probability, info.all_language_probs or []
            except Exception:  # noqa: BLE001
                pass
        if alle and sprache not in ERLAUBT:  # Rauschen landet gern bei exotischen Sprachen
            kand = [(l, q) for l, q in alle if l in ERLAUBT]
            if kand:
                sprache, p = max(kand, key=lambda x: x[1])
        erkannt, p_erkannt = sprache, p
        # Sprach-Layer (wie sprache.audio_sprache): erst die Sprache festlegen, dann in ihr transkribieren.
        # Mit bekannter Patientensprache kippt eine Kurzantwort („no“, „tak“) die Erkennung nicht mehr.
        if hint and sprache != hint:
            stark = (sprache and p >= WECHSEL_MIN and len(pcm) / 16000 >= WECHSEL_SEK
                     and not (_FAMILIE.get(sprache) and _FAMILIE.get(sprache) == _FAMILIE.get(hint)))
            if not stark:
                sprache = hint
        segs, _ = self.model.transcribe(pcm, language=sprache or None, vad_filter=True,
                                        initial_prompt=vocab if (sprache or "de") == "de" else VOCAB_EN if sprache == "en" else None)
        return {"text": " ".join(s.text.strip() for s in segs), "sprache": sprache, "sprache_audio": erkannt,
                "sprache_p": round(float(p_erkannt or 0), 3), "_gpu_s": time.perf_counter() - t0}


# ---------------------------------------------------------------- Hilfen (laufen im API-Container)

def resolve_model(name_or_url: str) -> str:
    s = ALIASES.get(name_or_url.strip(), name_or_url.strip())
    if "huggingface.co/" in s:
        s = s.split("huggingface.co/", 1)[1]
    return "/".join(s.strip("/").split("/")[:2])


_tier_cache: dict[str, tuple[str, float, float]] = {}


def pick_tier(repo: str) -> tuple[str, float, float]:
    """(GPU, $/h, Mrd. Parameter) – billigste GPU, in die bf16-Gewichte + Puffer passen."""
    if repo in _tier_cache:
        return _tier_cache[repo]
    import requests
    tok = os.environ.get("HF_TOKEN")
    r = requests.get(f"https://huggingface.co/api/models/{repo}", params={"expand[]": "safetensors"},
                     headers={"Authorization": f"Bearer {tok}"} if tok else {}, timeout=20)
    if r.status_code == 404:
        raise ValueError(f"Modell {repo} nicht gefunden")
    if r.status_code in (401, 403):
        raise ValueError(f"Kein Zugriff auf {repo} – Lizenz auf Hugging Face akzeptieren")
    params = ((r.json().get("safetensors") or {}).get("total")) or 8e9
    need = params * 2 / 1e9 * 1.5 + 4  # Gewichte bf16 + KV-Cache + Encoder
    for name, gb, price in TIERS:
        if need <= gb:
            _tier_cache[repo] = (name, price, params / 1e9)
            return _tier_cache[repo]
    raise ValueError(f"{repo} ist zu groß ({params/1e9:.0f} Mrd. Parameter)")


def _to_wav(audio: bytes) -> bytes:
    p = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", "pipe:0", "-ac", "1", "-ar", "16000", "-f", "wav",
                        "pipe:1"], input=audio, capture_output=True, check=True)
    return p.stdout


def _wav_concat(teile: list[bytes], pause_s: float = 0.4) -> bytes:
    """Mehrere Clips (MP3/WAV) zu einer 16-kHz-WAV mit kurzer Pause dazwischen (Sammelfrage = mehrere Antworten)."""
    import struct
    pcm = b""
    stille = b"\x00\x00" * int(16000 * pause_s)
    for i, t in enumerate(teile):
        p = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", "pipe:0", "-ac", "1", "-ar", "16000", "-f", "s16le", "pipe:1"],
                           input=t, capture_output=True, check=True).stdout
        pcm += (stille if i else b"") + p
    kopf = b"RIFF" + struct.pack("<I", 36 + len(pcm)) + b"WAVEfmt " + struct.pack("<IHHIIHH", 16, 1, 1, 16000, 32000, 2, 16) \
        + b"data" + struct.pack("<I", len(pcm))
    return kopf + pcm


def _make_chat(model: str, gpu: str | None, usage: list, max_tokens: int):
    repo = resolve_model(model)
    tier, price, _ = (gpu, PRICE[gpu], 0) if gpu else pick_tier(repo)
    handle = TIER_CLS[tier](model_id=repo)

    def chat(messages, json_schema=None, temperature=0.0, audio_b64=None):
        msgs = [dict(m) for m in messages]
        if audio_b64:
            last = msgs[-1]
            msgs[-1] = {"role": last["role"], "content": [
                {"type": "input_audio", "input_audio": {"data": audio_b64, "format": "wav"}},
                {"type": "text", "text": last["content"]}]}
        payload = {"messages": msgs, "temperature": temperature, "max_tokens": max_tokens}
        if json_schema:
            payload["response_format"] = {"type": "json_schema",
                                          "json_schema": {"name": "out", "schema": json_schema}}
        out = handle.chat.remote(payload)
        usage.append((tier, out.get("_gpu_s", 0)))
        return out["choices"][0]["message"]["content"]
    return chat


SIM_PROMPT = """Du bist ein Sanitäter bei einer Sichtung. Das ist die vollständige Beschreibung deines Patienten:
---
{fall}
---
Die Triage-App stellt dir eine Frage. Antworte kurz und gesprochen auf Deutsch (ein Satz), NUR mit Informationen
aus der Beschreibung. Steht die Antwort nicht in der Beschreibung, antworte genau: Weiß ich nicht."""


def _system_prompt(cfg: dict, ctx: dict) -> str:
    if cfg.get("harness") == "kern":  # Extraktions-Prompt (leer = Standard aus kern.py) + Instruktionen; keine Vorlagen
        if not (cfg.get("prompt") or "").strip():
            return ""
        return "\n\n".join(x for x in [cfg["prompt"], ctx.get("instructions") or ""] if x.strip())
    vorlage = (cfg.get("params") or {}).get("system_vorlage")
    if vorlage:  # komplett vom Team vorgegeben – nichts wird ergänzt
        sys.path.insert(0, "/root/core")
        from triage_core.vorlagen import fuellen
        return fuellen(vorlage, {"grundprompt": cfg.get("prompt") or "", "instruktionen": ctx.get("instructions") or "",
                                 "hintergrund": ctx.get("background") or "", "fall_tabelle": "",
                                 "format": (cfg.get("params") or {}).get("format") or ""})
    parts = [cfg.get("prompt") or ""]
    if ctx.get("instructions"):
        parts.append("Zusätzliche Anweisungen:\n" + ctx["instructions"])
    if ctx.get("background"):
        parts.append("Hintergrundinformationen zur Lage (nur als Kontext, keine Befunde daraus ableiten):\n"
                     + ctx["background"])
    if (cfg.get("params") or {}).get("format") and cfg.get("harness") not in ("frei", "fallwahl"):
        parts.append(cfg["params"]["format"])
    return "\n\n".join(p for p in parts if p.strip())


def run_one(cfg: dict, text: str, audio: bytes | None, ctx: dict | None = None) -> dict:
    """cfg: {model, gpu?, harness, input_mode, prompt, params}; ctx: {state, instructions, background}"""
    sys.path.insert(0, "/root/core")
    from triage_core import run

    ctx = ctx or {}
    usage: list = []
    transcript, audio_b64 = text or "", None
    p = cfg.get("params") or {}
    anzeige = None  # Transkript nur zum Anzeigen (wenn das Modell selbst hört)
    hint = ((ctx.get("state") or {}).get("sprache")) or None
    if audio:
        wav = _to_wav(audio)
        ohne_modell = cfg["harness"] == "regex" or not cfg.get("model") or cfg["model"] == "none"
        native = cfg.get("input_mode") == "audio_native" and not ohne_modell
        # Whisper läuft immer: liefert die Sprache und – auch wenn das Modell selbst hört – den Text für den Chat
        w_call = Whisper().transcribe.spawn(wav, p.get("vocab", VOCAB), hint, p.get("sprache") or None)
        if native:
            audio_b64 = base64.b64encode(wav).decode()
        w = w_call.get()
        usage.append(("whisper", w["_gpu_s"]))
        if native:
            anzeige = w["text"]
        else:
            transcript = w["text"]
        # Der Layer hat entschieden: die Sprache, in der transkribiert wurde, gilt auch für die Rückfrage.
        gewaehlt = w.get("sprache") or w.get("sprache_audio")
        p = {**p, "_audio_sprache": [gewaehlt, w.get("sprache_p", 0) if gewaehlt == w.get("sprache_audio") else 1.0],
             "_audio_entschieden": True}
    chat = None
    if cfg.get("model") and cfg["model"] != "none" and cfg["harness"] != "regex":
        chat = _make_chat(cfg["model"], cfg.get("gpu"), usage, int(p.get("max_tokens", 700)))
    p = {**p, "_teile": {"grundprompt": cfg.get("prompt") or "", "instruktionen": ctx.get("instructions") or "",
                         "hintergrund": ctx.get("background") or ""}}
    res = run(cfg["harness"], transcript, chat=chat, prompt=_system_prompt(cfg, ctx), state=ctx.get("state") or {},
              samples=int(p.get("samples", 1)), temperature=float(p.get("temperature", 0)),
              audio_b64=audio_b64, checks_enabled=p.get("checks"), opts=p)
    res.setdefault("system_prompt", _system_prompt(cfg, ctx))
    res["transcript"] = transcript or anzeige or ""
    if anzeige is not None:
        res["transcript_quelle"] = "whisper (nur Anzeige – das Modell hat das Audio selbst gehört)"
    res["cost_usd"] = round(sum(PRICE.get(t, 1) * s / 3600 for t, s in usage), 5)
    res["gpu"] = usage
    return res


def _sb():
    from supabase import create_client
    return create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_SERVICE_KEY"])


def _load_cfg(sb, config_id: str) -> dict:
    cfg = sb.table("configs").select("*, prompts(body)").eq("id", config_id).single().execute().data
    cfg["prompt"] = (cfg.get("prompts") or {}).get("body", "")
    cfg["gpu"] = (cfg.get("params") or {}).get("gpu")
    return cfg


# ---------------------------------------------------------------- Batch-Läufe

@app.function(image=api_image, secrets=secrets, timeout=3600)
def batch(run_id: str):
    from concurrent.futures import ThreadPoolExecutor
    from datetime import datetime, timezone
    sys.path.insert(0, "/root/core")
    from triage_core.metrics import summarize

    sb = _sb()
    r = sb.table("runs").select("*").eq("id", run_id).single().execute().data
    sb.table("runs").update({"status": "running"}).eq("id", run_id).execute()
    try:
        cfg = _load_cfg(sb, r["config_id"])
        ts = sb.table("testsets").select("protokoll").eq("id", r["testset_id"]).single().execute().data or {}
        if cfg["harness"] == "kern" and not (cfg.get("params") or {}).get("variante"):
            cfg["params"] = {**(cfg.get("params") or {}), "variante": ts.get("protokoll") or "mstart2025"}
        cases, off = [], 0
        while True:  # PostgREST liefert höchstens 1000 Zeilen pro Abfrage
            teil = (sb.table("cases").select("*, recordings(*)").eq("testset_id", r["testset_id"])
                    .order("created_at").range(off, off + 999).execute().data)
            cases += teil
            if len(teil) < 1000:
                break
            off += 1000
        if r.get("stichprobe"):  # feste Auswahl: gleiche Anzahl = gleiche Fälle (auch sauber/laut, da gleiche meta.id)
            import hashlib
            schluessel = lambda c: hashlib.sha256(str((c.get("meta") or {}).get("id") or c["id"]).encode()).hexdigest()  # noqa: E731
            cases = sorted(cases, key=schluessel)[: int(r["stichprobe"])]
        jobs = []
        for c in cases:
            recs = c.get("recordings") or []
            if r["use_audio"]:
                jobs += [(c, rec) for rec in recs]
            else:
                jobs.append((c, None))

        stand = {"t": 0.0, "abgebrochen": False}

        def abgebrochen() -> bool:
            if time.time() - stand["t"] > 5:
                stand["t"] = time.time()
                st = sb.table("runs").select("status").eq("id", run_id).single().execute().data["status"]
                stand["abgebrochen"] = st == "cancelled"
            return stand["abgebrochen"]

        def work(job):
            c, rec = job
            if abgebrochen():
                return None
            audio = sb.storage.from_("audio").download(rec["audio_path"]) if rec else None
            t0 = time.perf_counter()
            try:
                bg = r.get("background") or (cfg.get("params") or {}).get("background")
                ctx0 = {"background": bg, "instructions": r.get("instructions")}
                modus = r.get("dialog_mode") or "erster_satz"
                meta = c.get("meta") or {}
                hard = bool(meta.get("antworten"))
                audio_dialog = bool(rec) and hard and bool(meta.get("antworten_audio")) and cfg["harness"] in ("kern", "fallwahl", "frei")
                if audio_dialog:  # gesprochenes Testset: erster Satz + Antwort-Clips je Rückfrage
                    from triage_core.sim_hard import KLASS_SCHEMA, KLASS_SYS, simuliere_hard
                    sim_usage: list = []
                    sim_chat = _make_chat(cfg["model"], cfg.get("gpu"), sim_usage, 60)
                    clips: dict = {}

                    def lade(p):
                        if p not in clips:
                            clips[p] = sb.storage.from_("audio").download(p)
                        return clips[p]

                    def audio_fn(fs, _m=meta):
                        teile = [lade(_m["antworten_audio"][f]) for f in fs if f in _m["antworten_audio"]]
                        return _wav_concat(teile) if teile else None

                    out = simuliere_hard(lambda t, st, a=None: run_one(cfg, "" if a else t, a, {**ctx0, "state": st}),
                                         {**c, **meta}, max_runden=int((cfg.get("params") or {}).get("max_runden", 6)),
                                         klass_fn=lambda q: sim_chat([{"role": "system", "content": KLASS_SYS}, {"role": "user", "content": q}],
                                                                     json_schema=KLASS_SCHEMA, temperature=0),
                                         start=c["text"], audio_start=audio, audio_fn=audio_fn)
                    out["cost_usd"] = round(sum(v.get("cost_usd") or 0 for v in out["dialog"]) + sum(PRICE.get(t, 1) * g / 3600 for t, g in sim_usage), 5)
                    out["dialog_modus"] = "audio"
                    for i, d in enumerate(out.get("dialog") or []):  # welches Audio in welchem Schritt lief (zum Anhören im Lab)
                        vorher = (out["dialog"][i - 1].get("sim_felder") or []) if i else []
                        d["audio"] = [rec["audio_path"]] if i == 0 else [meta["antworten_audio"][f] for f in vorher if f in meta["antworten_audio"]]
                    out["transcript"] = (out["dialog"][0].get("sanitaeter") if out.get("dialog") else None)
                elif hard and not rec and (modus == "aus" or (modus == "ganz" and cfg["harness"] not in ("kern", "fallwahl", "frei"))):
                    from triage_core.sim_hard import ganzer_text
                    out = run_one(cfg, ganzer_text({**c, **meta}), None, ctx0)
                    out["dialog_modus"] = modus
                elif cfg["harness"] in ("kern", "fallwahl", "frei") and hard and not rec:
                    from triage_core.sim_hard import ganzer_text, simuliere_hard
                    sim_usage: list = []
                    sim_chat = _make_chat(cfg["model"], cfg.get("gpu"), sim_usage, 60)
                    from triage_core.sim_hard import KLASS_SCHEMA, KLASS_SYS

                    def klass_fn(frage):
                        return sim_chat([{"role": "system", "content": KLASS_SYS}, {"role": "user", "content": frage}],
                                        json_schema=KLASS_SCHEMA, temperature=0)

                    case_h = {**c, **meta}
                    out = simuliere_hard(lambda t, st: run_one(cfg, t, None, {**ctx0, "state": st}), case_h,
                                         max_runden=int((cfg.get("params") or {}).get("max_runden", 6)), klass_fn=klass_fn,
                                         start=c["text"] if modus == "erster_satz" else ganzer_text(case_h), kurz=bool((cfg.get("params") or {}).get("sim_kurz")))
                    out["cost_usd"] = round(sum(v.get("cost_usd") or 0 for v in out["dialog"]) + sum(PRICE.get(t, 1) * g / 3600 for t, g in sim_usage), 5)
                    out["dialog_modus"] = modus
                elif cfg["harness"] in ("kern", "fallwahl", "frei") and not rec and modus != "aus":
                    from triage_core.dialog import erster_satz, simuliere
                    sim_usage: list = []
                    sim_chat = _make_chat(cfg["model"], cfg.get("gpu"), sim_usage, 120)

                    def antwort_fn(frage, _c=c):
                        if not frage:
                            return None
                        a = sim_chat([{"role": "system", "content": (cfg.get("params") or {}).get("sim_prompt", SIM_PROMPT.replace("{fall}", "\x00")).replace("{fall}", _c["text"]).replace("\x00", _c["text"])},
                                      {"role": "user", "content": frage}], temperature=0).strip()
                        return None if not a or "weiß ich nicht" in a.lower() else a

                    start = erster_satz(c["text"]) if modus == "erster_satz" else c["text"]
                    out = simuliere(lambda t, st: run_one(cfg, t, None, {**ctx0, "state": st}),
                                    start, c.get("expected_fields"), antwort_fn=antwort_fn)
                    out["cost_usd"] = round(out["cost_usd"] + sum(PRICE.get(t, 1) * g / 3600 for t, g in sim_usage), 5)
                    out["dialog_modus"] = modus
                else:
                    out = run_one(cfg, "" if rec else c["text"], audio, ctx0)
            except Exception as e:  # noqa: BLE001
                out = {"fehler": str(e)[:800], "kategorie": None, "vorlaeufig": None, "cost_usd": 0}
            ms = round((time.perf_counter() - t0) * 1000)
            got = out.get("kategorie") or out.get("vorlaeufig")
            sb.table("results").insert({
                "run_id": run_id, "config_id": cfg["id"], "case_id": c["id"],
                "recording_id": rec["id"] if rec else None, "input_text": c["text"],
                "transcript": out.get("transcript"), "output": out, "category": out.get("kategorie"),
                "provisional": out.get("vorlaeufig"), "expected_category": c["expected_category"],
                "correct": got == c["expected_category"], "latency_ms": ms, "created_by": r["created_by"]}).execute()
            return {"erwartet": c["expected_category"], "ergebnis": out.get("kategorie"),
                    "vorlaeufig": out.get("vorlaeufig"), "ms": out.get("ms", ms), "cost": out.get("cost_usd", 0),
                    "fehler": bool(out.get("fehler")), "rueckfragen": out.get("rueckfragen")}

        with ThreadPoolExecutor(32) as ex:
            rows = [x for x in ex.map(work, jobs) if x is not None]
        stand["t"] = 0.0
        cost = round(sum(x["cost"] for x in rows), 4)
        m = summarize(rows)
        m["fehler"] = sum(x["fehler"] for x in rows)
        rq = [x["rueckfragen"] for x in rows if x.get("rueckfragen") is not None]
        if rq:
            m["rueckfragen_pro_fall"] = round(sum(rq) / len(rq), 2)
        sb.table("runs").update({"status": "cancelled" if abgebrochen() else "done", "metrics": m, "cost_usd": cost,
                                 "finished_at": datetime.now(timezone.utc).isoformat()}).eq("id", run_id).execute()
        sb.table("usage").insert({"user_id": r["created_by"], "kind": "batch", "model": cfg["model"],
                                  "cost_usd": cost}).execute()
    except Exception as e:  # noqa: BLE001
        sb.table("runs").update({"status": "failed", "error": str(e)[:800]}).eq("id", run_id).execute()
        raise


@app.function(image=api_image, timeout=4 * 3600 + 120)
def abkuehlen(gpu: str, repo: str, minuten: int):
    time.sleep(minuten * 60)
    key = f"{gpu}|{repo}"
    if _warm_bis(key) > time.time() + 30:  # inzwischen verlängert: der spätere Aufruf räumt auf
        return
    TIER_CLS[gpu](model_id=repo).update_autoscaler(min_containers=0)
    warm_stand.pop(key, None)


def _warm_bis(key: str) -> float:
    try:
        return float((warm_stand.get(key) or {}).get("bis", 0))
    except Exception:  # noqa: BLE001
        return 0.0


@app.function(image=api_image, timeout=4 * 3600 + 120)
def whisper_abkuehlen(minuten: int):
    time.sleep(minuten * 60)
    if _warm_bis("whisper") > time.time() + 30:
        return
    Whisper().update_autoscaler(min_containers=0)
    warm_stand.pop("whisper", None)


# ---------------------------------------------------------------- HTTP-API

@app.function(image=api_image, secrets=secrets, timeout=900, scaledown_window=600, memory=2048)
@modal.concurrent(max_inputs=20)
@modal.asgi_app()
def api():
    from fastapi import Depends, FastAPI, File, Form, HTTPException, Request, UploadFile

    web = FastAPI(title="triage-lab")

    def auth(req: Request):
        if req.headers.get("authorization") != f"Bearer {os.environ['TRIAGE_API_KEY']}":
            raise HTTPException(401)

    @web.get("/health")
    def health():
        return {"ok": True, "aliases": ALIASES, "tiers": TIERS}

    @web.get("/faelle", dependencies=[Depends(auth)])
    def faelle():
        import json as _json
        return _json.loads(open("/root/knowledge/faelle.json").read())

    @web.post("/chat", dependencies=[Depends(auth)])
    async def raw_chat(req: Request):
        """Rohzugang für die iOS-App (Entwicklung ohne Modell auf dem Gerät):
        {model, system, user, audio_b64?, json_schema?(Objekt), max_tokens?} -> {content, cost_usd}"""
        import asyncio
        body = await req.json()
        usage: list = []
        chat = _make_chat(body.get("model", "medgemma-e4b"), body.get("gpu"), usage, int(body.get("max_tokens", 700)))
        msgs = [{"role": "system", "content": body.get("system", "")}, {"role": "user", "content": body.get("user", "")}]
        content = await asyncio.to_thread(chat, msgs, body.get("json_schema"), float(body.get("temperature", 0)),
                                          body.get("audio_b64"))
        return {"content": content, "cost_usd": round(sum(PRICE.get(t, 1) * g / 3600 for t, g in usage), 5)}

    @web.get("/vorlagen", dependencies=[Depends(auth)])
    def vorlagen():
        """Alle Standard-Vorlagen und festen Texte, damit das Labor zeigen und überschreiben kann, was ans Modell geht."""
        sys.path.insert(0, "/root/core")
        from triage_core.vorlagen import PLATZHALTER, STANDARD
        from triage_core.frei import FORMAT, SCHEMA
        from triage_core.fallwahl import faelle_tabelle, load_faelle, schema
        from triage_core.kern import STANDARD_PARAMS, STANDARD_TEXTE
        f = load_faelle()
        return {"kern": {"texte": STANDARD_TEXTE, "params": STANDARD_PARAMS}, "standard": STANDARD, "platzhalter": PLATZHALTER, "frei_format": FORMAT, "frei_schema": SCHEMA,
                "fallwahl_tabelle": faelle_tabelle(f), "fallwahl_schema": schema(f)}

    @web.post("/model-info", dependencies=[Depends(auth)])
    async def model_info(req: Request):
        body = await req.json()
        repo = resolve_model(body["model"])
        try:
            gpu, price, params = pick_tier(repo)
        except ValueError as e:
            raise HTTPException(400, str(e))
        return {"repo": repo, "gpu": gpu, "usd_per_h": price, "params_b": round(params, 2)}

    @web.post("/run", dependencies=[Depends(auth)])
    async def run_endpoint(config: str = Form(...), text: str = Form(""), context: str = Form("{}"),
                           user_id: str = Form(""), audio: UploadFile | None = File(None)):
        cfg = json.loads(config)
        data = await audio.read() if audio else None
        try:
            res = run_one(cfg, text, data, json.loads(context))
        except Exception as e:  # noqa: BLE001
            raise HTTPException(500, str(e)[:800])
        if user_id:
            try:
                _sb().table("usage").insert({"user_id": user_id, "kind": "infer", "model": cfg.get("model"),
                                             "cost_usd": res["cost_usd"]}).execute()
            except Exception:  # noqa: BLE001
                pass
        return res

    @web.post("/transcribe", dependencies=[Depends(auth)])
    async def transcribe(audio: UploadFile = File(...), hint: str = Form("")):
        return Whisper().transcribe.remote(_to_wav(await audio.read()), VOCAB, hint or None)

    @web.post("/batch", dependencies=[Depends(auth)])
    async def start_batch(req: Request):
        body = await req.json()
        return {"call_id": batch.spawn(body["run_id"]).object_id}

    @web.get("/warm", dependencies=[Depends(auth)])
    async def warm_status():
        """Welche Maschinen gerade warm gehalten werden (und bis wann)."""
        jetzt, laeuft = time.time(), []
        for key, v in warm_stand.items():
            if isinstance(v, dict) and float(v.get("bis", 0)) > jetzt:
                laeuft.append({"key": key, **v})
        return {"jetzt": jetzt, "laeuft": laeuft}

    @web.post("/warm", dependencies=[Depends(auth)])
    async def warm(req: Request):
        """Modell starten; mit "minuten" > 0 bleibt es so lange warm (kein Kaltstart), danach wieder automatisch aus."""
        body = await req.json()
        repo = resolve_model(body.get("model", "medgemma-e4b"))
        gpu = body.get("gpu") or pick_tier(repo)[0]
        minuten = max(0, min(int(body.get("minuten") or 0), 240))
        obj = TIER_CLS[gpu](model_id=repo)
        key, jetzt = f"{gpu}|{repo}", time.time()
        if body.get("aus"):  # Maschine ausschalten: nichts mehr warm halten, Container laufen nach der Leerlaufzeit aus
            obj.update_autoscaler(min_containers=0)
            warm_stand.pop(key, None)
            if body.get("whisper"):
                Whisper().update_autoscaler(min_containers=0)
                warm_stand.pop("whisper", None)
            return {"ok": True, "aus": True, "repo": repo, "gpu": gpu}
        if minuten:
            obj.update_autoscaler(min_containers=1)
            seit = (warm_stand.get(key) or {}).get("seit") if _warm_bis(key) > jetzt else None
            warm_stand[key] = {"repo": repo, "gpu": gpu, "seit": seit or jetzt, "bis": jetzt + minuten * 60}
            abkuehlen.spawn(gpu, repo, minuten)
        obj.chat.spawn({"messages": [{"role": "user", "content": "ok"}], "max_tokens": 1})
        if body.get("whisper"):  # Spracherkennung gleich mit starten, sonst wartet die erste Aufnahme auf deren Kaltstart
            import struct
            stille = b"RIFF" + struct.pack("<I", 36 + 32000) + b"WAVEfmt " + struct.pack("<IHHIIHH", 16, 1, 1, 16000, 32000, 2, 16) + b"data" + struct.pack("<I", 32000) + bytes(32000)
            try:
                if minuten:
                    Whisper().update_autoscaler(min_containers=1)
                    warm_stand["whisper"] = {"repo": "whisper", "gpu": "L4", "seit": jetzt, "bis": jetzt + minuten * 60}
                    whisper_abkuehlen.spawn(minuten)
                Whisper().transcribe.spawn(stille, VOCAB, "en")
            except Exception as e:  # das Modell läuft trotzdem warm
                print("whisper warm:", e)
        return {"ok": True, "repo": repo, "gpu": gpu, "warm_minuten": minuten,
                "kosten_usd_max": round(PRICE.get(gpu, 2) * minuten / 60, 2)}

    return web
