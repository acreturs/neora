<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/neora-dark.svg">
    <img src="assets/neora-light.svg" alt="neora – offline voice triage" width="460">
  </picture>
</p>

<p align="center"><b>Voice triage for mass-casualty incidents.</b><br>
OneAIM Connect Make-or-hack-athon, Open Track, December 2026</p>

> This is not the repository we developed in: that one was very messy. This repository is a copy that contains only
> what we actually used (core, demo, training, infrastructure), not the web app we used for testing and the other
> things we tried. The agent session script was run on the main repository.

---

A first responder speaks to the phone. Neora writes down the findings, asks only for what is still missing and
returns the mSTaRT category (red / yellow / green / black). The language model never decides the category: it only
extracts findings with a verbatim quote; the code checks them and applies the protocol.

## How it works

```
microphone ─► Whisper (speech to text) ─► Gemma 4 E4B (findings + quotes) ─► triage core (checks, mSTaRT rules) ─► category or follow-up question
   demo/            backend/                    Ollama locally  or  Modal              core/ + knowledge/
```

| Folder | Content |
|---|---|
| `demo/` | Demo website (Next.js): the app in an iPhone frame |
| `backend/` | Local server (FastAPI): Whisper, then the triage core; calls the language model over an OpenAI-compatible API |
| `core/` | Triage core: extraction prompt, quote checks, cross-check, mSTaRT rules, follow-up questions, language layer, tests |
| `knowledge/` | mSTaRT decision tree as JSON |
| `cloud/` | Optional: the language model on Modal (`modal_llm.py`) |
| `training/` | Test sets, training data generation, the overnight architecture search and a local evaluation script |
| `demo-lauf/` | Recorded demo and gold-standard runs with a comparison across models (`Gold-Vergleich.pdf`) |
| `pitch/` | Slides (`Neora_Pitch.pdf`) and speaker notes |
| `sessions/` | AI agent sessions (`sessions.zip`, secrets and embedded images removed) and the organisers' `collect_sessions.py` |

Requirements: Python 3.10+, Node.js 20+, `ffmpeg`.

## Option A: everything local

Needs [Ollama](https://ollama.com/download) and about 10 GB of disk space.

```bash
git clone https://github.com/acreturs/neora.git
cd neora
./start.sh
```

Open <http://localhost:3000>. `start.sh` pulls `gemma4:e4b` with Ollama, installs the backend and the website and
starts both. Whisper (`small` on CPU, `large-v3-turbo` with a GPU) downloads on the first recording.
After the first run no internet connection is needed.

## Option B: language model on Modal

For computers without a GPU. Website, backend and Whisper stay local; only the language model runs on a
[Modal](https://modal.com) GPU, which shuts down 2 minutes after the last request.

```bash
pip install modal && modal setup
modal secret create neora-llm LLM_API_KEY=<long-random-string>
modal deploy cloud/modal_llm.py           # prints https://<workspace>--neora-llm-serve.modal.run

LLM_BASE_URL=https://<workspace>--neora-llm-serve.modal.run/v1 \
LLM_API_KEY=<long-random-string> \
LLM_MODEL=google/gemma-4-E4B-it \
./start.sh
```

The first request after a pause waits 1–3 minutes for the GPU to start. Check the connection at
<http://localhost:8000/health>.

## Settings

| Variable | Default | Meaning |
|---|---|---|
| `LLM_BASE_URL` | `http://127.0.0.1:11434/v1` | Any OpenAI-compatible server (Ollama, llama.cpp, LM Studio, vLLM, Modal) |
| `LLM_MODEL` | `gemma4:e4b` | Model name on that server |
| `LLM_API_KEY` | `lokal` | Bearer key (only needed for Modal) |
| `WHISPER_MODEL` | `large-v3-turbo` with GPU, else `small` | faster-whisper model |

## Using the demo

1. Tap the app icon, answer the initial assessment (attack / violence, CBRN hazard), choose the protocol.
2. Add a patient and hold the red button while speaking, or type with the keyboard button.
3. The app shows the findings with their quotes and either a follow-up question or the category.

The microphone only works on `localhost` or over HTTPS.

## Training and evaluation

The demo runs on the unchanged Gemma 4 E4B. Our work went into three things:

1. **Data**: dialogue test sets and 1,502 checked training cases in 12 languages, also as speech with incident noise.
2. **Architecture search** around a small model in an overnight run (`training/optimierung/`).
3. **LoRA fine-tuning** (rank 16) of several small models in that run. It did not help significantly: with our
   architecture the base model was already at the ceiling (Gemma 4 E4B 1.000 vs. 0.994 on `hard-dev`), so we ship
   the base model. The fine-tuning ran on a university cluster; scripts and adapters are not included.

| Path | What it does | Runs locally? |
|---|---|---|
| `training/eval_lokal.py` | Runs the triage core as a dialogue on a test set and reports accuracy, missed reds and questions per case | yes |
| `training/daten/` | Dialogue test sets (`hard-dev`, `hard-test`, `hard2-*`, `hard-test-asr`) | data |
| `training/audio/daten/train.jsonl` | 1,502 checked training cases in 12 languages | data |
| `training/audio/trainingsfaelle.py` | Generates those cases: ground truth drawn in code, phrased by a model, verified by a second pass | Modal |
| `training/audio/vertonen.py` | Turns cases into speech (Piper, XTTS-v2) with and without incident noise | Modal |
| `training/audio/stt_test.py` | Speech-to-text benchmark across Whisper sizes | Modal |
| `training/optimierung/` | The overnight run: programme, runner, pipelines, results, report with plots (`aus_homeserver/BERICHT.md`) | Modal |
| `training/modal_backend.py` | The cloud backend we used during development (vLLM + Whisper on Modal), for reference | Modal |

```bash
backend/.venv/bin/python training/eval_lokal.py --set hard-dev --n 40     # quick sample with your local model
backend/.venv/bin/python training/eval_lokal.py --set hard-test           # full test set, 250 cases
PYTHONPATH=core backend/.venv/bin/python -m pytest -q core/tests          # unit tests, no model needed
```

The scripts marked "Modal" are the record of how data and results were produced; they expect a Modal account and
partly a Supabase project, and some paths refer to our development repository. Third-party data used in the
overnight run (TRIAGE benchmark, Syn-STARTS, TriageEdge) is not included, see `training/optimierung/daten/README.md`.

**Headline result** (`training/optimierung/aus_homeserver/BERICHT.md`): on `hard-test` (250 cases, 118 red, never
looked at during development) the core with Gemma 4 E4B reached an accuracy of 0.972, missed 0 of 118 red patients
and asked 1.08 follow-up questions per case.

## Limits

Research prototype, not a medical device. Do not use it on real patients.
