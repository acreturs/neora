"""Lokales Backend für die Neora-Demo: dieselbe Pipeline wie im Triage-Lab, aber ohne Cloud.

  Aufnahme ──► Whisper (faster-whisper, lokal) ──► Text ──► triage_core (Methode „kern“) ──► Kategorie / Rückfrage
                                                              │
                                                              └─► Sprachmodell über eine lokale OpenAI-kompatible
                                                                  Schnittstelle (Ollama, llama.cpp, LM Studio, vLLM)

Start:  uvicorn server:app --port 8000      (im Ordner backend/, siehe README)

Einstellungen über Umgebungsvariablen:
  LLM_BASE_URL   Standard http://127.0.0.1:11434/v1   (Ollama)
  LLM_MODEL      Standard gemma4:e4b
  LLM_API_KEY    Standard "lokal" (lokale Server prüfen ihn nicht)
  WHISPER_MODEL  Standard large-v3-turbo mit GPU, sonst small
  WHISPER_DEVICE Standard auto (cuda, wenn vorhanden, sonst cpu)
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from functools import lru_cache
from pathlib import Path

import requests
from fastapi import FastAPI, File, Form, HTTPException, UploadFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "core"))
from triage_core import run  # noqa: E402

LLM_BASE_URL = os.environ.get("LLM_BASE_URL", "http://127.0.0.1:11434/v1").rstrip("/")
LLM_MODEL = os.environ.get("LLM_MODEL", "gemma4:e4b")
LLM_API_KEY = os.environ.get("LLM_API_KEY", "lokal")

# --- Sprach-Layer, identisch zum Lab-Backend (training/modal_backend.py)
WECHSEL_MIN, WECHSEL_SEK = 0.9, 2.5  # Sprach-Layer: Sprache des Patienten bleibt, außer eine längere Äußerung ist eindeutig anders
_FAMILIE = {"ar": "arab", "fa": "arab", "ru": "kyr", "uk": "kyr"}
ERLAUBT = {"de", "en", "pl", "it", "fr", "es", "pt", "tr", "ru", "uk", "ar", "fa", "nl", "ro", "cs", "sk", "hr", "sl", "bs",
           "sr", "sq", "bg", "el", "sv", "da", "no", "fi", "hu", "lt", "lv", "et", "he", "hi", "ur", "vi", "zh", "ja", "ko", "so"}
VOCAB = ("Sichtung, mSTaRT, Atemfrequenz, AF, Radialispuls, Rekapillarisierung, Rekap, Schnappatmung, "
         "gehfähig, ansprechbar, Blutung, spritzt, Oberschenkel, pro Minute")
VOCAB_EN = ("Triage, mSTaRT, respiratory rate, breaths per minute, radial pulse, capillary refill, agonal breathing, "
            "can walk, follows commands, bleeding, spurting, thigh, wrist")


app = FastAPI(title="Neora – lokales Backend")


# ---------------------------------------------------------------- Sprache zu Text

@lru_cache(maxsize=1)
def whisper():
    from faster_whisper import WhisperModel
    geraet = os.environ.get("WHISPER_DEVICE", "auto")
    if geraet == "auto":
        try:
            import ctranslate2
            geraet = "cuda" if ctranslate2.get_cuda_device_count() > 0 else "cpu"
        except Exception:  # noqa: BLE001
            geraet = "cpu"
    name = os.environ.get("WHISPER_MODEL") or ("large-v3-turbo" if geraet == "cuda" else "small")
    print(f"[whisper] lade {name} auf {geraet} …", flush=True)
    return WhisperModel(name, device=geraet, compute_type="float16" if geraet == "cuda" else "int8")


def to_wav(audio: bytes) -> bytes:
    """Beliebiges Browser-Audio (webm, mp4, wav) nach 16 kHz mono WAV. Braucht ffmpeg."""
    p = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", "pipe:0", "-ac", "1", "-ar", "16000", "-f", "wav", "pipe:1"],
                       input=audio, capture_output=True, check=True)
    return p.stdout


def transcribe(wav: bytes, hint: str | None = None, fest: str | None = None) -> dict:
    """Erst die Sprache aus dem Audio bestimmen, dann in ihr transkribieren.
    hint = Sprache der vorigen Äußerung (bleibt bei Kurzantworten), fest = vorab gewählte Sprache."""
    import numpy as np
    m = whisper()
    pcm = np.frombuffer(wav[44:], dtype=np.int16).astype(np.float32) / 32768.0

    def prompt(sp):
        return VOCAB if sp == "de" else VOCAB_EN if sp == "en" else None

    if fest in ERLAUBT:
        segs, _ = m.transcribe(pcm, language=fest, vad_filter=True, initial_prompt=prompt(fest))
        return {"text": " ".join(s.text.strip() for s in segs), "sprache": fest, "sprache_audio": fest, "sprache_p": 1.0}
    sprache, p, alle = None, 0.0, []
    try:
        sprache, p, alle = m.detect_language(pcm, vad_filter=True, language_detection_segments=2)
    except Exception:  # noqa: BLE001  (zu kurz / ältere Version)
        try:
            _, info = m.transcribe(pcm, vad_filter=True)
            sprache, p, alle = info.language, info.language_probability, info.all_language_probs or []
        except Exception:  # noqa: BLE001
            pass
    if alle and sprache not in ERLAUBT:  # Rauschen landet gern bei exotischen Sprachen
        kand = [(l, q) for l, q in alle if l in ERLAUBT]
        if kand:
            sprache, p = max(kand, key=lambda x: x[1])
    erkannt, p_erkannt = sprache, p
    if hint and sprache != hint:
        stark = (sprache and p >= WECHSEL_MIN and len(pcm) / 16000 >= WECHSEL_SEK
                 and not (_FAMILIE.get(sprache) and _FAMILIE.get(sprache) == _FAMILIE.get(hint)))
        if not stark:
            sprache = hint
    segs, _ = m.transcribe(pcm, language=sprache or None, vad_filter=True, initial_prompt=prompt(sprache or "de"))
    return {"text": " ".join(s.text.strip() for s in segs), "sprache": sprache, "sprache_audio": erkannt,
            "sprache_p": round(float(p_erkannt or 0), 3)}


# ---------------------------------------------------------------- Sprachmodell

def make_chat(max_tokens: int):
    def chat(messages, json_schema=None, temperature=0.0, audio_b64=None):
        payload = {"model": LLM_MODEL, "messages": messages, "temperature": temperature, "max_tokens": max_tokens}
        if json_schema:
            payload["response_format"] = {"type": "json_schema", "json_schema": {"name": "out", "schema": json_schema}}
        try:
            r = requests.post(f"{LLM_BASE_URL}/chat/completions", json=payload, timeout=240,
                              headers={"Authorization": f"Bearer {LLM_API_KEY}"})
        except requests.ConnectionError as e:
            raise RuntimeError(f"Sprachmodell nicht erreichbar unter {LLM_BASE_URL} – läuft Ollama / llama-server?") from e
        if r.status_code >= 400:
            raise RuntimeError(f"Sprachmodell antwortet mit {r.status_code}: {r.text[:300]}")
        return r.json()["choices"][0]["message"]["content"]
    return chat


# ---------------------------------------------------------------- Endpunkte

@app.get("/health")
def health():
    """Zeigt, ob das Sprachmodell erreichbar ist (ohne etwas zu laden)."""
    try:
        r = requests.get(f"{LLM_BASE_URL}/models", timeout=5, headers={"Authorization": f"Bearer {LLM_API_KEY}"})
        modelle = [m.get("id") for m in r.json().get("data", [])]
        return {"ok": True, "llm": LLM_BASE_URL, "modell": LLM_MODEL, "modell_vorhanden": LLM_MODEL in modelle, "modelle": modelle}
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "llm": LLM_BASE_URL, "modell": LLM_MODEL, "fehler": str(e)[:200]}


@app.post("/run")
async def run_endpoint(config: str = Form(...), text: str = Form(""), context: str = Form("{}"),
                       audio: UploadFile | None = File(None)):
    """config: {harness, params}; context: {state}. Mit audio wird erst transkribiert."""
    cfg, ctx = json.loads(config), json.loads(context)
    p = dict(cfg.get("params") or {})
    t0 = time.perf_counter()
    transcript = text or ""
    try:
        data = await audio.read() if audio else None
        if data:
            hint = ((ctx.get("state") or {}).get("sprache")) or None
            w = transcribe(to_wav(data), hint, p.get("sprache") or None)
            transcript = w["text"]
            gewaehlt = w.get("sprache") or w.get("sprache_audio")
            p.update(_audio_sprache=[gewaehlt, w.get("sprache_p", 0) if gewaehlt == w.get("sprache_audio") else 1.0],
                     _audio_entschieden=True)
        harness = cfg.get("harness") or "kern"
        chat = None if harness == "regex" else make_chat(int(p.get("max_tokens", 700)))
        res = run(harness, transcript, chat=chat, prompt=cfg.get("prompt") or "", state=ctx.get("state") or {},
                  samples=int(p.get("samples", 1)), temperature=float(p.get("temperature", 0)), opts=p)
    except subprocess.CalledProcessError as e:
        raise HTTPException(400, f"Audio konnte nicht gelesen werden (ffmpeg): {e.stderr.decode(errors='replace')[:300]}")
    except Exception as e:  # noqa: BLE001
        raise HTTPException(500, str(e)[:800])
    res["transcript"] = transcript
    res["sekunden"] = round(time.perf_counter() - t0, 2)
    return res
