# Saathi Claim: build plan (working document)

Source: "HackOdisha 6.0 Winning Plan: Voice Claim Intake Agent" (Gnani PS2).
Scope of this build: everything except deployment and real API keys.

## 0. Facts verified against Gnani docs (docs.gnani.ai)

| Service | Endpoint | Notes |
|---|---|---|
| Prisma v3.0 STT (stream) | `wss://api.vachana.ai/stt/v3/stream` | Config in upgrade headers: `x-api-key-id`, `language_code` (`hi-IN`, `indic-auto`, or up to 4 comma-separated), `model: prisma-v3.0` (default is v2.5!), `x-sample-rate`, `format`. Binary frames of exactly 1024 bytes PCM16 mono at real-time pace. `{"type":"commit"}` flushes. Server messages: `connected`, `speech_start`, `processing`, `transcript{text, detected_language_code}`, `error`. |
| Prisma v3.0 STT (REST) | `POST https://api.vachana.ai/stt/v3` | multipart `audio_file`, `model`, `language_code`, `format`. Max 30 s. Used as fallback + eval. |
| Evon v3.5 LLM | `POST https://api.vachana.ai/v1/chat/completions` | OpenAI-compatible. `reasoning_effort: "none"` to disable thinking (on by default, slow). `response_format: json_schema`. **Output PII masking** -> IDs must never round-trip through the LLM (matches plan rule). |
| Timbre v3.0 TTS (stream) | `wss://api.vachana.ai/api/v1/tts` | Header `X-API-Key-ID`. JSON request `{text, model, voice, language, audio_config}`; replies are JSON `audio` messages with base64 chunks, then `complete`. Connection reusable. |
| Timbre v3.0 TTS (REST) | `POST https://api.vachana.ai/api/v1/tts/inference` | Binary audio response. Used to pre-generate static phrases. |

Voices (v3.0, all support 10 languages): Shivani, Lakshmi, Sneha, ... (default `Shivani`).
Languages: hi, en, kn, ta, te, ml, mr, pa, bn, gu (`-IN`).

## 1. Architecture

```
Browser (PTT button, AudioWorklet 16 kHz PCM16, noiseSuppression/echoCancellation/AGC)
  |  wss  (signed session token, origin check, size+rate limits)
FastAPI  app/main.py
  |- session.py   per-call orchestrator
  |    |- services/gnani_stt.py   relay to Prisma stream (REST fallback from buffered PCM)
  |    |- nlu/injury.py           keyword+negation detector, runs FIRST on every utterance
  |    |- dialogue/engine.py      deterministic state machine (pure, unit-tested)
  |    |    |- nlu/normalizer.py, validators.py, registry.py, corrections.py (IDs: code only)
  |    |    |- nlu/datetime_resolver.py, intents.py, parts.py
  |    |- services/evon.py        field extraction / intent / injury classifier (async, timeout, rule fallback)
  |    |- nlu/guardrail.py        no-promise output filter on every reply
  |    |- services/gnani_tts.py   streaming TTS + disk cache + pre-generated static audio
  |- store.py     SQLite claim store
  |- /claim/{id}  claim summary page
```

Key rules
1. State machine decides what to ask; Evon only extracts free-text fields / intent / injury.
2. Policy and vehicle numbers: normalizer -> validator -> registry fuzzy match -> char read-back -> explicit confirm. No LLM.
3. Injury keyword detector runs before slot filling; positive -> instant pre-generated "call 112" audio, status `halted_injury`. Evon injury classifier runs async on every utterance; a late positive interrupts and halts.
4. Every outgoing reply passes the guardrail filter before TTS.
5. Works without keys: rules-only NLU, typed input, browser speechSynthesis. Lets judges/devs test offline.

## 2. Dialogue states

`GREETING(what happened?)` -> `INJURY_Q` -> `POLICY` -> `POLICY_CONFIRM` -> `VEHICLE` -> `VEHICLE_CONFIRM`
-> `DATETIME` (-> `DATETIME_AMPM` if unclear) -> `LOCATION` -> `PARTS` -> `THIRD_PARTY` -> (`TP_VEHICLE` -> `TP_VEHICLE_CONFIRM`)
-> `SUMMARY_CONFIRM` -> `COMPLETE`.
Global: `HALTED_INJURY` (from any state; resume only on "we are safe"), `ask_outcome` -> neutral line, `repeat` -> repeat last prompt.
Opportunistic fill: datetime/location/parts/third-party extracted from any utterance skip their questions.
Confirm states: "no" alone -> "which part is wrong?"; correction patterns -> segment edit -> full read-back again.

## 3. Work breakdown (in build order)

- [x] P0 Read plan + verify Gnani API contracts
- [x] 1 Skeleton: config, .env.example, requirements, .gitignore, FastAPI app, static UI shell
- [x] 2 NLU core (pure python, tests first-class)
  - normalizer: digit words (en, hi roman+Devanagari, kn, ta, te, ml, mr, bn, gu, pa), native digits,
    double/triple, "oh", letter names (en + Devanagari + roman), "M for Mango"/"M se Mango", merged tokens
  - validators: vehicle regex (standard + BH), state/UT codes, position-aware 0/O 1/I 5/S 8/B repair, policy 6-20
  - registry: 50 synthetic policies+vehicles, confusable-weighted edit distance (<=2) suggestion
  - corrections: "X nahi Y", "not X, Y", position ("last ka number 7 hai", "first letter"), segment names, restart, full replacement
  - read-back: segment grouping, character speech
  - injury: multilingual keywords, negation windows, positive bias, "safe" detection
  - intents: yes/no/repeat/restart/ask_outcome/safe multilingual
  - datetime: aaj/kal/parso/today/yesterday + times + subah/shaam/raat, IST, AM/PM ambiguity
  - parts: multilingual parts dictionary; guardrail filter
- [x] 3 Dialogue engine + multilingual prompt templates (10 languages, English IDs inside)
- [x] 4 Gnani clients: STT stream relay + REST fallback, Evon JSON extraction, TTS stream + cache + REST
- [x] 5 Session orchestrator + WebSocket protocol + security (tokens, origin, rate limit, headers, size caps, PII-safe logs)
- [x] 6 Frontend: PTT (hold + tap), worklet, live transcript, claim card with segment chips, injury banner (tel:112), language picker, text fallback, PCM playback with barge-in; claim summary page
- [x] 7 Store + claim summary API
- [x] 8 Tests (pytest) for all NLU + engine flows (happy path, correction, injury, negation, AM/PM, no-promise)
- [x] 9 Eval: 48 scripted claims x 4-5 languages, text-level harness (STT-style errors), audio harness (Timbre TTS -> noise mix clean/10/5 dB -> Prisma REST -> engine), injury recall eval, results.md
- [x] 10 Tools: pregen static audio, Gnani smoke test, Claude synthetic data gen, Adaption dataset export, shadow custom injury model hook
- [x] 11 Docs: README (problem, architecture, setup, accuracy table, guardrails, synthetic data statement), SPONSORS.md, Dockerfile, render.yaml
- [x] 12 Run everything: tests, text eval, local server smoke (no keys)

## 3b. Build status (13 Dec 2026)
All items above done and verified locally: 103 unit tests pass; text eval 100% (clean + noisy, 5 languages);
injury keyword layer 100% recall / 0% false alarms on 85 labelled cases; full call driven over the real
WebSocket and through the real UI in headless Edge (demo mode). The eval harness found and fixed 6 bugs.
Not verified here (needs keys / Docker daemon): live Gnani calls, audio eval, Docker image build.

## 4. Left for the owner (after this build)
1. Put keys in `.env` (GNANI_API_KEY, optional PRUNE_*, ANTHROPIC_API_KEY, ADAPTION model URL).
2. `python -m tools.smoke_gnani` -> verifies STT/LLM/TTS contracts with real keys.
3. `python -m tools.pregen_audio` -> static audio for all languages.
4. `python -m eval.run_audio_eval --limit N --yes` -> noisy accuracy table (spends credits; capped).
5. Deploy (Dockerfile / render.yaml), set ALLOWED_ORIGINS + SECRET_KEY, ArgosX scan, screenshots for SPONSORS.md.
