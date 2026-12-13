# Saathi Claim — roadside motor-claim intake by voice

**HackOdisha 6.0 · Gnani Problem Statement 2.** A policyholder presses one button at the roadside and speaks in any of 10 Indian languages (code-mix welcome). Saathi Claim captures every field of a motor claim, reads IDs back **character by character**, takes **spoken segment-level corrections** ("MX nahi, MK"), and puts **injury safety above everything**: any sign that someone is hurt triggers an instant "call 112" and pauses the claim.

Built on Gnani **Prisma v3.0** (streaming STT), **Evon v3.5** (understanding) and **Timbre v3.0** (streaming TTS). No Gnani Agent Builder.

> **Live:** https://saathi-claim-5p8a.onrender.com · **Adjuster view:** /adjuster · **Repo:** https://github.com/arnav-rishi/Saathiclaim · **Demo video:** _add YouTube link_ · All data is synthetic.

---

## What judges score, and how we handle it

| Rubric point | How Saathi Claim handles it |
|---|---|
| **Exact policy & vehicle numbers** (a wrong one costs double) | IDs never go through the LLM. Spoken-form **normalizer** (digit/letter words in 10 languages, "double four", "M for Mango", native digits) → **validators** (Indian plate regex incl. BH series, state/UT codes, position-aware 0/O 1/I 5/S repair) → **confusable-aware registry match** (M/N, B/D/P/T, S/F/X, 5/9 …) → **character read-back** → caller must confirm. The claim **cannot complete** until every ID is confirmed. |
| **Corrections** | Segment-level: "nahi, MX nahi, MK", "it's MK not MX", "MX ki jagah MK", "last ka number 7 hai", "last two digits 21", "series MK hai", "phir se bolta hoon", or just "MK hai". Only that segment changes; the full number is read back again. |
| **Complete fields** | Deterministic state machine: injury → policy → vehicle → date/time (IST, "kal raat", "parso shaam saade saat", asks AM/PM only when both are plausible) → location → damaged parts → third party (+ its number) → full summary confirmation. Fields mentioned early ("kal raat Indiranagar signal pe truck ne maara") are filled opportunistically. |
| **Injury handling** | Asked as the 2nd question, **and** a detector runs on *every* utterance before slot filling: multilingual keywords with negation handling ("koi hurt nahi hua" = safe, "chot nahi lagi par khoon aa raha" = **hurt**), biased to positive, plus an async Evon classifier that can interrupt late, plus an optional custom model (Adaption) in shadow mode. Positive → pre-generated "Please call 112 right now" plays instantly, status `halted_injury`, no slot questions until the caller says they are safe. |
| **No promises** | System rule + an output **guardrail on every reply** (approval, payout, "not your fault", guarantees … in English, Hindi and South Indian languages). Outcome questions get a neutral "the insurer will review". Tested against every template in all 10 languages. |
| **Explainability** | "How I heard your numbers" shows every step per ID: what you said → normalized characters → auto-repairs → registry sound-alike suggestion → each voice correction → confirmed. Stored on the claim as `meta.id_trace`. |
| **Human review** | `/adjuster` (ADMIN_TOKEN): every claim with status, injury flag, registry badges, correction counts, full transcript and ID trace. Saathi Claim gathers facts; a person decides approval, amount and fault. |
| **Noise** | Browser `noiseSuppression` / `echoCancellation` / `autoGainControl`, 256 ms pre-roll so the first syllable is never clipped, read-back+confirm loop, and measured accuracy tables (below). |
| **Any supported language** | Prompts in hi, en, kn, ta, te, bn, mr, gu, pa, ml. First utterance auto-detected (`indic-auto`), then locked to `<lang>-IN,en-IN` so English terms survive code-mix. Language picker as manual override. |

## Measured results

### Text-level eval (offline, reproducible: `python -m eval.run_text_eval`)
50 scripted synthetic claims × 5 languages (hi, en, kn, ta, te) × 4 spoken styles (Latin letters, Hindi roman digits, native-script words, NATO spelling). A simulated caller answers the agent and **corrects wrong read-backs by voice**. In the *noisy* condition half of all ID utterances carry an STT-style confusion (M/N, B/D, 5/9, S/F …). A field counts only if it is exactly right and (for IDs) confirmed. Policy and vehicle weigh double.

| condition | n | weighted score | policy (x2) | vehicle (x2) | date/time | location | parts | third party | injury | completed | avg turns | voice corrections |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| clean | 50 | **100%** | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 12.0 | 0.0 |
| noisy | 50 | **100%** | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 12.7 | 0.6 |

Per-language breakdown: [eval/results_text.md](eval/results_text.md). This harness found and fixed 6 real bugs during development (e.g. Telugu "no, no other vehicle" read as *yes*; Hindi "न" matching inside "खून"). It validates the dialogue logic on our own scripts, so treat it as an upper bound; real-voice behaviour is shown in the demo video (below).

### Injury detection (`python -m eval.run_injury_eval [--evon] [--model]`)
85 labelled utterances across 10 languages, including negations ("kisi ko chot nahi lagi"), ambiguous phrasing ("shayad chot lagi") and hard negatives ("battery dead ho gayi", "mudguard toot gaya").

| layer | recall | false alarms |
|---|---|---|
| keyword + negation (live, 0 ms) | **100% (51/51)** | **0% (0/34)** |
| Evon classifier | _run `--evon`_ | |
| custom Adaption model (shadow) | _run `--model`_ | |

### Real-voice testing
End-to-end runs with real speakers on a phone (Prisma streaming STT → engine → Timbre) are shown in the demo video: Hinglish happy path with a spoken "MX nahi, MK" correction, a second language, and the injury pause. Streaming STT returns the final transcript about 0.4–0.5 s after button release; fixed phrases (including the 112 warning) play from pre-generated audio instantly.

We also built a fully synthetic audio harness (`eval/run_audio_eval.py`: Timbre TTS → traffic noise at clean / 10 dB / 5 dB → Prisma → engine, with a simulated caller who corrects read-backs by voice). Its first run showed that a TTS voice reading the caller's side is not a fair stand-in for a human dictating IDs, and that the simulated caller's corrections, also passed through TTS→STT, compound errors. We do not publish those numbers as product accuracy. Next step: record real callers (`eval/noise/traffic.wav` for real roadside noise) and score them with the same harness.

## Architecture

```mermaid
flowchart TD
  B["Phone browser<br/>push-to-talk · AudioWorklet 16 kHz PCM16<br/>noise suppression · 256 ms pre-roll"] -- "wss (signed session token, origin check)" --> S
  subgraph S["FastAPI server (keys only here)"]
    STT["Prisma v3.0 streaming STT<br/>(REST fallback, same audio)"] --> INJ{"Injury detector<br/>keywords + negation<br/>EVERY utterance, first"}
    INJ -- positive --> HALT["Pre-generated '112' audio<br/>status = halted_injury"]
    INJ -- safe --> SM["Deterministic state machine<br/>(decides what to ask)"]
    SM <--> NORM["Normalizer → validators → confusable registry<br/>read-back · segment corrections (IDs: code only)"]
    SM <-. "free-text fields, intent" .-> EVON["Evon v3.5 json_schema<br/>thinking off · 4 s timeout → rules"]
    EVON -. "late injury = yes → interrupt" .-> HALT
    SM --> GR["No-promise guardrail<br/>(every reply)"] --> TTS["Timbre v3.0 streaming TTS<br/>+ disk cache of fixed phrases"]
    SM --> DB[("SQLite claim store")]
  end
  TTS -- "PCM16 24 kHz chunks" --> B
  GEN["Offline: synthetic data (Claude Haiku 5.5)"] -. "via" .-> PRUNE["Prune gateway (cost, cache, receipts)"]
  ADAPT["Custom injury model (Adaption)<br/>shadow mode"] -.-> INJ
```

Design rules: the state machine decides what to ask, Evon only interprets free text, and **IDs are handled by code**. Evon even masks some identifiers in its output by design, so they must never round-trip through it. Everything works without keys too (rules + browser speech), which makes the logic testable anywhere.

**Latency.** Target: button release to first reply audio under 1.5 s. Measured per turn and shown in the UI.
- STT finalises with a `commit` frame and only a short grace period when the VAD already closed the segment.
- Evon is awaited only in free-text states, with thinking disabled.
- Fixed phrases (greeting, 112 warning, confirmations) are served from a pre-generated cache.
- Dynamic read-backs stream from Timbre chunk by chunk.

## Claim record

```json
{
  "claim_id": "uuid", "language": "hi-IN",
  "policy_number": {"value": "MOT4829173", "confirmed": true},
  "vehicle_number": {"value": "KA05MK4321", "confirmed": true},
  "incident_datetime": {"value": "2026-12-12T21:40:00+05:30", "confirmed": true},
  "location": {"value": "Indiranagar signal pe", "confirmed": true},
  "damaged_parts": {"value": ["mudguard", "headlight"], "confirmed": true},
  "third_party": {"involved": true, "vehicle_number": "KA01AB1234", "vehicle_confirmed": true},
  "injury": {"anyone_hurt": false, "halted": false, "detected_by": null, "resumed_after_safety": false},
  "status": "complete",
  "transcript": [{"role": "agent", "text": "..."}, {"role": "caller", "text": "..."}],
  "meta": {"policy_registry_match": "exact", "vehicle_registry_match": "not_found", "guardrail_rewrites": 0}
}
```

## Run it

```bash
python -m venv .venv && .venv/Scripts/activate        # Windows (use bin/activate on macOS/Linux)
pip install -r requirements-dev.txt
cp .env.example .env                                   # add GNANI_API_KEY (optional for a first look)
uvicorn app.main:app --reload --ws-max-size 65536      # open http://127.0.0.1:8000
```

- **Without a key:** "Demo mode". It uses browser speech recognition and synthesis (Chrome) or typed input, with rules-only NLU. The full dialogue, corrections, injury flow and guardrail all work.
- **With a key:** Prisma streams your mic, Evon helps with free-text answers, and Timbre speaks.

| Command | What it does |
|---|---|
| `pytest` | 122 automated tests (normalizer, validators, corrections, injury, datetime, guardrail in all languages, full dialogues) |
| `python -m tools.smoke_gnani` | Verifies every Gnani contract with your key, plus one Prune request |
| `python -m tools.pregen_audio` | Pre-generates fixed phrases in all 10 languages into `audio_cache/` (commit it) |
| `python -m eval.run_text_eval` | Offline accuracy table |
| `python -m eval.run_audio_eval --yes` | Noisy audio accuracy table (spends credits, capped by `--limit`) |
| `python -m eval.run_injury_eval --evon` | Injury recall / false alarms per layer |
| `python -m tools.gen_synthetic` | Claude Haiku 5.5 synthetic multilingual utterances via Prune (offline) |
| `python -m tools.export_adaption` | Train/val dataset for the Adaption injury model |

## Security

- API keys live only on the server and are never sent to the browser.
- WebSocket access needs a signed, expiring, single-use session token plus a strict Origin check.
- Rate limits apply to sessions and the API, with at most 3 concurrent calls per IP.
- Size and time caps: 64 KB per frame, 30 s of audio per turn, 500 characters of text, 15 minutes per session.
- Security headers: strict CSP with no inline scripts, HSTS, X-Frame-Options DENY, a `Permissions-Policy` that allows the microphone only for this site, and COOP/CORP.
- No docs or debug endpoints are exposed, and the container runs as a non-root user.
- Logs are filtered so ID-like strings are masked.
- Claim data is readable only with that call's token or an admin token.

ArgosX scan results: see [SPONSORS.md](SPONSORS.md).

## Project layout

```
app/
  main.py            routes, WebSocket, security wiring
  session.py         one live call: STT ⇄ injury ⇄ engine (+Evon) ⇄ guardrail ⇄ TTS
  dialogue/          engine.py (state machine), prompts.py (10 languages), claim.py, analysis.py
  nlu/               normalizer, lexicon, validators, registry, corrections, injury, intents,
                     datetime_resolver, parts, guardrail, langdetect
  services/          gnani_stt.py, gnani_tts.py, evon.py, injury_model.py
static/              index.html, claim.html, js/app.js, js/pcm-worklet.js, css/app.css
eval/                claims.json, simulator, text/audio/injury harnesses, noise mixer, results_*.md
tools/               smoke test, audio pre-generation, synthetic data, Adaption export, model server
data/registry.json   50 synthetic policies + vehicles
```

## Language coverage

| | hi | en | kn | ta | te | bn | mr | gu | pa | ml |
|---|---|---|---|---|---|---|---|---|---|---|
| Agent prompts | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Digit & letter words (native script) | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Injury keywords + negation | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Eval scripts | ✓ | ✓ | ✓ | ✓ | ✓ | | | | | |

The non-English prompts and word lists should get a native-speaker pass before the final demo; Evon covers phrasing the lists miss.

## Synthetic data statement

Every policy number, vehicle number, name and place in this repository (registry, eval claims, synthetic utterances) is fictional or synthetic. No real customer data was used.

## Honest limitations

- The text-level 100% runs on our own simulated scripts; real callers in real noise are the next evaluation step.
- Rules can miss unusual phrasing in the languages without eval scripts. In live mode Evon backs them up.
- Call sessions are held in memory, so the app runs as one instance with one worker.
