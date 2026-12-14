# Neora – offline voice triage

Submission repository for the OneAIM Connect Make-or-hack-athon (thats not the one we worked in but that one was very messy -> this repo is a copy only including the stuff actually used -> training, infra, etc. not the webapp we used for testing and other things we tried arround with). But the agent summary script was run on the main repository. 

A first responder at a mass-casualty incident speaks to the phone. Neora writes down the findings, asks only for
what is still missing, and returns the mSTaRT category (red / yellow / green / black). The language model never
decides the category: it only extracts findings with a verbatim quote, the code checks them and applies the protocol.

Everything in this repository runs on your own computer. No cloud account is needed.

## What is in here

| Folder | Content |
|---|---|
| `demo/` | The demo website (Next.js): the app in an iPhone frame, as shown in the pitch |
| `backend/` | Local server (FastAPI): speech-to-text with Whisper, then the triage core |
| `core/` | The triage core (`triage_core`): extraction prompt, quote checks, cross-check, mSTaRT rules, follow-up questions, language layer, unit tests |
| `knowledge/` | mSTaRT decision tree and case list as JSON |
| `training/` | Data generation, test sets, the overnight optimisation run and a local evaluation script |
| `pitch/` | Slides (`Neora_Pitch.pdf`) and speaker notes |
| `demo-lauf/` | Recorded demo and gold-standard runs with a comparison across models |
| `sessions/` | `collect_sessions.py` from the organisers (AI agent sessions, see below) |

## Run the demo locally

Requirements: Python 3.10+, Node.js 20+, `ffmpeg`, and [Ollama](https://ollama.com) for the language model.
About 10 GB of free disk space for the models. A GPU helps but is not required.

```bash
git clone https://github.com/acreturs/neora.git
cd neora
./start.sh
```

Then open <http://localhost:3000>. The first start downloads the language model (`gemma4:e4b`, several GB) and,
on the first recording, the Whisper model.

`start.sh` does four things; you can also do them by hand:

```bash
# 1. language model
ollama pull gemma4:e4b            # ollama serve must be running

# 2. backend
cd backend
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/uvicorn server:app --port 8000

# 3. website (second terminal)
cd demo
npm install
npm run dev                       # http://localhost:3000
```

Check that the backend sees the model: <http://localhost:8000/health>.

### Which models, and where they come from

You do not download any model file by hand. Two models are needed and both are fetched automatically on first use.

| Model | Used for | Fetched by | Source | Size | Stored in |
|---|---|---|---|---|---|
| Gemma 4 E4B (`gemma4:e4b`) | Reads the findings out of the transcript | `ollama pull gemma4:e4b` (done by `start.sh`) | [ollama.com/library/gemma4](https://ollama.com/library/gemma4) | several GB, see the Ollama page for the exact size | `~/.ollama/models` |
| Whisper `small` (CPU) or `large-v3-turbo` (GPU) | Speech to text | The backend, on the first recording | Hugging Face, via the `faster-whisper` package | about 0.5 GB (`small`) or 1.6 GB (`large-v3-turbo`) | `~/.cache/huggingface` |

Notes:

- Install Ollama from <https://ollama.com/download> (macOS, Windows, Linux). After installation `ollama serve` runs
  in the background; `start.sh` starts it if it is not running.
- No Hugging Face account or token is needed for these two models.
- After the first run everything works without an internet connection.
- To use another model, pull it with Ollama and start with `LLM_MODEL=<name> ./start.sh`. The measured results in
  this repository were obtained with Gemma 4 E4B (`google/gemma-4-E4B-it` on Hugging Face); other models behave
  differently, see `demo-lauf/Gold-Vergleich.pdf`.
- On a laptop without a GPU expect a few seconds per answer for the language model and for Whisper `small`.
  Set `WHISPER_MODEL=large-v3-turbo` for better transcripts if you have a GPU.
- The iPhone app uses the same model as an on-device file (`litert-community/gemma-4-E4B-it-litert-lm` on
  Hugging Face). It is not needed for this web demo.

### Settings

| Variable | Default | Meaning |
|---|---|---|
| `LLM_BASE_URL` | `http://127.0.0.1:11434/v1` | Any OpenAI-compatible local server (Ollama, llama.cpp `llama-server`, LM Studio, vLLM) |
| `LLM_MODEL` | `gemma4:e4b` | Model name on that server |
| `WHISPER_MODEL` | `large-v3-turbo` with a GPU, otherwise `small` | faster-whisper model |
| `WHISPER_DEVICE` | `auto` | `cuda` or `cpu` |
| `BACKEND_URL` | `http://127.0.0.1:8000` | Where the website finds the backend |

The server must support JSON-schema constrained output (`response_format: json_schema`); Ollama, llama.cpp and vLLM do.

### Using the demo

1. Tap the app icon, describe the incident once (or skip), choose the protocol.
2. Add a patient and hold the red button while speaking, or type with the keyboard button.
3. The app shows what it understood, the findings with their quotes, and either a follow-up question or the category.
4. The language pill ("Auto") fixes the spoken language if automatic detection picks the wrong one.
5. Tap the logo to start over.

The microphone only works on `localhost` or over HTTPS (browser rule).

## Tests

```bash
PYTHONPATH=core backend/.venv/bin/python -m pytest -q core/tests      # 15 unit tests, no model needed
```

## Training and evaluation

The demo runs on the unchanged Gemma 4 E4B. Our work went into three things:

1. **Building and voicing data** – test sets and 1,502 training cases in 12 languages (`training/audio/`).
2. **Searching for the best architecture** around a small model in an overnight run (`training/optimierung/`).
3. **LoRA fine-tuning** (rank 16, on extraction turns derived from the training split) of several small models in
   that run. It did not help significantly: with our architecture the base model was already at the ceiling
   (report, section 5.5: Gemma 4 E4B 1.000 vs. 0.994 on `hard-dev`, not significant). We therefore ship the base
   model, which also keeps the export to the phone simple. The fine-tuning scripts and adapters ran on a university
   cluster and are not part of this repository.

| Path | What it does | Runs locally? |
|---|---|---|
| `training/eval_lokal.py` | Runs the triage core as a dialogue on a test set with your local model and reports accuracy, missed reds and questions per case | yes |
| `training/daten/` | Dialogue test sets (`hard-dev`, `hard-test`, `hard2-*`, `hard-test-asr`): first utterance, hidden answers per finding, expected category | data |
| `training/audio/daten/train.jsonl` | 1,502 checked training cases in 12 languages (prepared for an audio LoRA, not yet trained) | data |
| `training/audio/trainingsfaelle.py` | Generates those cases: draws the ground truth in code, lets a model phrase it, verifies it with a second pass | needs Modal |
| `training/audio/vertonen.py` | Turns cases into speech (Piper, XTTS-v2) with and without incident noise | needs Modal |
| `training/audio/stt_test.py` | Speech-to-text benchmark across Whisper sizes | needs Modal |
| `training/optimierung/` | The overnight run: programme, experiment runner (`lauf.py`), pipelines, per-run results (`ergebnisse.jsonl`), report with plots (`aus_homeserver/BERICHT.md`) | needs Modal |
| `training/modal_backend.py` | The cloud backend we used during development (vLLM + Whisper on Modal), for reference | needs Modal |

Local evaluation:

```bash
backend/.venv/bin/python training/eval_lokal.py --set hard-dev --n 40      # quick sample
backend/.venv/bin/python training/eval_lokal.py --set hard-test            # full test set, 250 cases
backend/.venv/bin/python training/eval_lokal.py --set hard-dev --demo      # with the relaxed demo switches
```

The scripts marked "needs Modal" are included as the record of how data and results were produced. They expect a
Modal account and, in part, a Supabase project, and some paths refer to the layout of our development repository.

Headline result of the overnight run (details and confidence intervals in `training/optimierung/aus_homeserver/BERICHT.md`):
on `hard-test` (250 cases, 118 red, never looked at during development) the core with Gemma-4 E4B reached an accuracy
of 0.972 and missed 0 of 118 red patients, with 1.08 follow-up questions per case.

Third-party data used in the overnight run (TRIAGE benchmark, Syn-STARTS, TriageEdge) is not included; see
`training/optimierung/daten/README.md`. Our own test sets are in `training/daten/`.

## Demo switches

The demo relaxes three things compared with the measured standard configuration (`demo/src/lib/kernTexte.ts`):

- A patient described as lying, trapped, unconscious or carried counts as not walking; the app does not ask again.
- Critical bleeding or a respiratory rate above 30 or below 10 gives red even if the patient can walk. This departs
  from the mSTaRT order (walking first) and is switched off by default in the core (`alarm_vor_gehen`).
- "Above 35 per minute" is accepted as a respiratory rate (`zahl_ungefaehr`).

## Limits

- Research prototype, not a medical device. Do not use it on real patients.
- Speech recognition degrades in noise; a wrong transcript can lead to an extra question.
- Local setup: website, backend, Whisper on CPU and the triage core were tested together on Linux. The call to the
  language model was tested against a stand-in server, not against Ollama itself; all measured results come from the
  same core running on vLLM (`training/modal_backend.py`). Speed depends on your hardware.

## AI agent sessions

`sessions/collect_sessions.py` is the organisers' script. Run it in the project folder on every machine the team
used; it writes `sessions.zip`. The archive is not part of this repository because the transcripts are unredacted
and large. Check it for secrets before submitting.
