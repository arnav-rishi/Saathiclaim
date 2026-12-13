# Sponsor products used in ClaimVoice

The live voice path (STT → understanding → TTS) is entirely **Gnani**. The other sponsors measure, secure and document it, measure, secure and document it. None of them touch the ID-accuracy path.

---

## Gnani: Prisma v3.0, Evon v3.5, Timbre v3.0 (the live agent)

| Model | Job | Where in the code |
|---|---|---|
| **Prisma v3.0** | Streaming STT per push-to-talk turn (`wss://api.vachana.ai/stt/v3/stream`, 1024-byte PCM16 frames, `commit` on release). It uses `indic-auto` for the first utterance and then `<lang>-IN,en-IN` with `format=codemix`. The REST `/stt/v3` endpoint is the fallback and is also used for evals. The model is set explicitly because the server default is v2.5. | [app/services/gnani_stt.py](app/services/gnani_stt.py) |
| **Evon v3.5** | Structured understanding of free-text answers (location, damaged parts, date/time hints, intent, language) through `json_schema`, with thinking disabled. It also runs as an asynchronous injury classifier on every utterance and can interrupt. It never extracts IDs. | [app/services/evon.py](app/services/evon.py) |
| **Timbre v3.0** | Streaming TTS over WebSocket (base64 PCM chunks forwarded to the browser). The REST endpoint pre-generates every fixed phrase in 10 languages, so the 112 warning plays instantly. | [app/services/gnani_tts.py](app/services/gnani_tts.py), [tools/pregen_audio.py](tools/pregen_audio.py) |

Evidence: live URL, demo video, [eval/results_text.md](eval/results_text.md), [eval/results_injury.md](eval/results_injury.md), `tools/smoke_gnani.py` output.
_Screenshot: Gnani console credit usage_ → `docs/img/gnani_usage.png`

## Prune: gateway for the offline Claude calls

- **What it does:** Prune's hosted gateway (`https://api.withprune.com/v1`, OpenAI-compatible) fronts every Claude Haiku 5.5 call that generates synthetic training/test data. It provides caching, cost tracking, a vaulted Anthropic key (the key lives in Prune, not in our scripts) and signed receipts.
- **Where:** [app/services/prune.py](app/services/prune.py) (provider-neutral messages, JSON parsing), used by [tools/gen_synthetic.py](tools/gen_synthetic.py) and the Prune check in [tools/smoke_gnani.py](tools/smoke_gnani.py).
- **Why not the live path:** hosted Prune routes to Claude, OpenAI, Gemini and OpenRouter, not Gnani. The live voice agent calls Gnani Evon directly, which also keeps latency down.
- Cost / cache-hit screenshot: `docs/img/prune_dashboard.png`
- Signed receipt: `docs/img/prune_receipt.png`

## Synthetic multilingual data (Claude, offline)

- **What it does:** Claude Haiku 5.5 (via Prune) generates labelled caller utterances in 5+ languages. These cover injury vs no-injury (including negation and ambiguous phrasing), messy spoken IDs, corrections, and STT-style errors. It is used offline only; the live voice path is 100% Gnani.
- **Where:** [tools/gen_synthetic.py](tools/gen_synthetic.py) writes `data/synthetic/gen_*.jsonl`; seed rows are in [data/synthetic/sample.jsonl](data/synthetic/sample.jsonl).
- **Reused by:** the Adaption training set, and `eval/run_injury_eval.py --extra` as additional test cases.
- Dataset size: _N rows, X languages_ · sample rows: _paste 5_

## Adaption: dataset optimisation + custom injury model

- **What it does:** optimises the synthetic dataset and trains a small injury classifier. The weights are ours to keep.
- **Where:**
  - [tools/export_adaption.py](tools/export_adaption.py) builds the train/val split. The 85-case test set is held out and never trained on.
  - [app/services/injury_model.py](app/services/injury_model.py) runs the model as a third detector layer.
  - [tools/injury_model_server.py](tools/injury_model_server.py) serves downloaded weights.
- **Policy:** the model runs in **shadow mode** and its verdicts are logged next to the keyword and Evon verdicts (hashed text, no PII). It moves to the live path (`INJURY_MODEL_LIVE=true`) only if it raises recall without adding latency.
- Before/after: `python -m eval.run_injury_eval --evon --model`

| layer | recall | false alarms | latency |
|---|---|---|---|
| keyword + negation | 100% (51/51) | 0% (0/34) | ~0 ms |
| Evon | _fill_ | _fill_ | _fill_ |
| Adaption model | _fill_ | _fill_ | _fill_ |

## ArgosX: security scan of the deployed app

Hardening already in place:
- Server-only keys, HTTPS with HSTS, a strict CSP with no inline JavaScript, and strict origin checks.
- Signed, expiring, single-use WebSocket tokens.
- Rate limits, frame/turn/text/session size caps, and a per-IP concurrency cap.
- No OpenAPI or docs endpoints, PII-redacting logs, and a non-root container.

Steps: deploy → scan the live URL at https://getargosx.com/events/hackodisha-6 → fix → rescan.

| | score | notes |
|---|---|---|
| before | _fill_ | |
| after fixes | _fill_ | |

## Graphify: repo knowledge graph

Connect the GitHub repo at https://graphify.com and use the graph or wiki with the coding agent through MCP or the CLI.
- Graph screenshot: `docs/img/graphify_graph.png`
- One flagged change: _e.g. "dialogue/engine.py depends on nlu/corrections.py; changing locate_q affects confirm flow"_

## Teamski, Fueler, Livefolio, ResumeFit

Team agent for planning and repo review (Teamski), and portfolio or resume entries after submission. Add links here.
