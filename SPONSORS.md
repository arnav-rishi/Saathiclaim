# Sponsor products used in Saathi Claim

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
- **Run:** AutoScientist run `66971e9d-0342-4864-83c5-4d27f31bb5bd`, started from code with [tools/adaption_train.py](tools/adaption_train.py). Base model Qwen 3.5 4B with LoRA, 145 training rows, 3 iterations. **Succeeded with a best win rate of 0.47** against the baseline; the 0.70 early-stop target was not reached, so a larger dataset is the next lever. Screenshot: `docs/img/adaption_run.png`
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

Steps: deployed to https://saathi-claim-5p8a.onrender.com → scanned with ArgosX (https://getargosx.com/events/hackodisha-6) → fixed each finding one at a time with a regression test → redeployed → rescanned.

| | score | notes |
|---|---|---|
| first scan | _fill_ | 7 findings, all LOW: accessibility (heading order, main landmark, content outside landmarks) and SEO (Open Graph tags, canonical link). No security findings. |
| after fixes | **99** | Headings now step one level at a time; one `<main>` landmark wraps all content; Open Graph tags + 1200×630 share card; canonical links on every page. Guarded by `tests/test_html_a11y_seo.py` |

Screenshot: `docs/img/argosx_score.png`

## Graphify: repo knowledge graph

Connect the GitHub repo at https://graphify.com and use the graph or wiki with the coding agent through MCP or the CLI.
- Graph screenshot: `docs/img/graphify_graph.png`
- One flagged change: _e.g. "dialogue/engine.py depends on nlu/corrections.py; changing locate_q affects confirm flow"_

## Teamski: shared team agent

- **What it did:** our Teamski project "Saathi Claim" holds the team's shared AI agent (built-in Qwen 3.8 27B) with the project context loaded: README, SPONSORS and DEMO. We used it to prepare for judging: a rubric-by-rubric self-review against Gnani PS2, a list of likely judge questions with answers, and a pre-submission risk check. Its suggestions fed into DEMO.md and the Devfolio write-up.
- Screenshot: `docs/img/teamski_agent.png`

## Livefolio: public portfolio

- **What it did:** we created our Livefolio developer portfolio during HackOdisha, to be the public home for Saathi Claim.
- Link: https://arnav-mishra.livefolio.me/ · Screenshot: `docs/img/livefolio.png`
