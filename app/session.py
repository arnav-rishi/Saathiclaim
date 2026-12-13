"""One live call: browser WebSocket <-> STT <-> injury check <-> engine (+Evon) <-> guardrail <-> TTS."""
from __future__ import annotations

import asyncio
import json
import logging
import time

from fastapi import WebSocket, WebSocketDisconnect

from . import store
from .config import settings
from .dialogue.engine import HALTED, ClaimEngine, Reply
from .nlu import injury as injury_kw
from .nlu import langdetect
from .nlu.validators import segment_policy, segment_vehicle
from .services import evon, injury_model
from .services.gnani_stt import SttStream, stt_language_param
from .services.gnani_tts import TtsSession

log = logging.getLogger("claimvoice.session")


class CallSession:
    def __init__(self, ws: WebSocket, claim_id: str) -> None:
        self.ws = ws
        self.engine = ClaimEngine()
        self.engine.claim.claim_id = claim_id
        self.tts = TtsSession()
        self.stt: SttStream | None = None
        self.speak_task: asyncio.Task | None = None
        self.turn_lock = asyncio.Lock()
        self.seq = 0
        self.started = time.monotonic()
        self.live = settings.live_ai
        self._bg: set[asyncio.Task] = set()

    # ------------------------------------------------------------------ io helpers
    async def send(self, obj: dict) -> None:
        try:
            await self.ws.send_text(json.dumps(obj, ensure_ascii=False))
        except Exception:
            pass

    def _spawn(self, coro) -> asyncio.Task:
        t = asyncio.create_task(coro)
        self._bg.add(t)
        t.add_done_callback(self._bg.discard)
        return t

    def public_claim(self) -> dict:
        d = self.engine.claim.to_dict()
        d.pop("transcript", None)
        d["state"] = self.engine.state
        d["reference"] = self.engine.claim.reference
        d["pending"] = {k: self.engine.pending.get(k) for k in ("field", "value", "suggested")} if self.engine.pending else None
        c = self.engine.claim
        d["display"] = {
            "policy": segment_policy(str(c.policy_number.value)) if c.policy_number.value else [],
            "vehicle": segment_vehicle(str(c.vehicle_number.value)) if c.vehicle_number.value else [],
            "tp_vehicle": segment_vehicle(c.third_party["vehicle_number"]) if c.third_party["vehicle_number"] else [],
            "pending": (segment_policy if d["pending"]["field"] == "policy" else segment_vehicle)(str(d["pending"]["value"]))
            if d["pending"] and d["pending"].get("value") else [],
        }
        return d

    async def push_claim(self) -> None:
        await self.send({"type": "claim", "claim": self.public_claim()})
        try:
            store.save(self.engine.claim.to_dict())
        except Exception as e:  # storage must never break the call
            log.warning("store failed: %s", type(e).__name__)

    # ------------------------------------------------------------------ main loop
    async def run(self) -> None:
        await self.send({"type": "ready", "claim_id": self.engine.claim.claim_id, "live": self.live,
                         "tts": "gnani" if self.live else "browser", "stt": "gnani" if self.live else "browser",
                         "languages": langdetect.LANG_NAMES})
        try:
            while True:
                if time.monotonic() - self.started > settings.max_session_s:
                    await self.send({"type": "error", "message": "session_expired"})
                    break
                msg = await self.ws.receive()
                if msg.get("type") == "websocket.disconnect":
                    break
                if msg.get("bytes") is not None:
                    if self.stt is not None:
                        await self.stt.send(msg["bytes"])
                    continue
                raw = msg.get("text")
                if not raw or len(raw) > 4096:
                    continue
                try:
                    data = json.loads(raw)
                except ValueError:
                    continue
                await self.on_message(data)
        except WebSocketDisconnect:
            pass
        finally:
            await self.cleanup()

    async def on_message(self, data: dict) -> None:
        typ = data.get("type")
        if typ == "hello":
            lang = data.get("lang")
            if lang and lang != "auto":
                self.engine.set_language(lang)
            reply = self.engine.start()
            await self.push_claim()
            await self.speak(reply, None)
        elif typ == "set_lang":
            lang = data.get("lang")
            if lang == "auto":
                self.engine.lang_locked = False
            elif lang:
                self.engine.set_language(lang)
            await self.push_claim()
        elif typ == "ptt_start":
            await self.stop_speaking()
            if self.stt:
                await self.stt.close()
            lang_param = stt_language_param(self.engine.lang if self.engine.lang_locked else None)
            self.stt = SttStream(lang_param)

            async def partial(text: str) -> None:
                await self.send({"type": "stt_partial", "text": text})

            self.stt.on_partial = partial
            await self.stt.start()
        elif typ == "ptt_end":
            stt, self.stt = self.stt, None
            if stt is None:
                return
            t_release = time.perf_counter()
            res = await stt.finish()
            await self.process_turn(res.text, langdetect.from_bcp47(res.language), t_release, res.latency_ms, res.source)
        elif typ == "text":
            text = str(data.get("text") or "")[: settings.max_text_chars]
            await self.stop_speaking()
            await self.process_turn(text, None, time.perf_counter(), 0, "typed")
        elif typ == "interrupt":
            await self.stop_speaking()
        elif typ == "ping":
            await self.send({"type": "pong"})

    # ------------------------------------------------------------------ one turn
    async def process_turn(self, text: str, detected: str | None, t_release: float, stt_ms: int, stt_src: str) -> None:
        async with self.turn_lock:
            text = text.strip()
            await self.send({"type": "user", "text": text, "lang": detected, "stt_ms": stt_ms, "stt_source": stt_src})
            eng = self.engine
            t_nlu = time.perf_counter()
            analysis = None
            evon_task = None
            kw = injury_kw.detect(text) if text else None
            if text and self.live:
                last_q = " ".join(s.text for s in eng.last_prompt)
                evon_task = asyncio.create_task(evon.analyze(text, last_q, eng.state, eng.lang))
            model_task = asyncio.create_task(injury_model.classify(text)) if text and settings.injury_model_url else None

            # Injury keyword hit -> act immediately, never wait for the LLM.
            if evon_task and not (kw and kw.positive) and eng.wants_llm():
                try:
                    analysis = await asyncio.wait_for(asyncio.shield(evon_task), timeout=settings.llm_timeout_s)
                except asyncio.TimeoutError:
                    analysis = None
            if model_task and settings.injury_model_live and not (kw and kw.positive):
                try:
                    m, _ = await asyncio.wait_for(asyncio.shield(model_task), timeout=1.0)
                    if m and analysis is not None:
                        analysis.injury = "yes"
                except asyncio.TimeoutError:
                    pass

            reply = eng.handle(text, analysis, detected)
            nlu_ms = int((time.perf_counter() - t_nlu) * 1000)
            await self.push_claim()
            await self.speak(reply, t_release, stt_ms=stt_ms, nlu_ms=nlu_ms)

            # Evon (layer 2) and custom model (layer 3) keep checking injury in the background.
            if text:
                self._spawn(self._late_injury_check(text, kw.positive if kw else False, evon_task, model_task))

    async def _late_injury_check(self, text: str, kw_pos: bool, evon_task, model_task) -> None:
        evon_yes = model_yes = None
        model_ms = 0
        try:
            if evon_task:
                a = await evon_task
                evon_yes = (a.injury == "yes") if a else None
            if model_task:
                model_yes, model_ms = await model_task
        except Exception:
            pass
        if settings.injury_model_url:
            injury_model.log_shadow(text, kw_pos, evon_yes, model_yes, model_ms)
        eng = self.engine
        late_positive = evon_yes or (settings.injury_model_live and model_yes)
        if late_positive and eng.state != HALTED and not eng.claim.injury["resumed_after_safety"] and eng.claim.status != "complete":
            async with self.turn_lock:
                if eng.state == HALTED:
                    return
                await self.stop_speaking()
                reply = eng.halt_for_injury("evon" if evon_yes else "custom_model")
                await self.push_claim()
                await self.speak(reply, None)

    # ------------------------------------------------------------------ speaking
    async def stop_speaking(self) -> None:
        if self.speak_task and not self.speak_task.done():
            self.speak_task.cancel()
            try:
                await self.speak_task
            except (asyncio.CancelledError, Exception):
                pass
            await self.send({"type": "stop_audio"})
        self.speak_task = None

    async def speak(self, reply: Reply, t_release: float | None, stt_ms: int = 0, nlu_ms: int = 0) -> None:
        await self.stop_speaking()
        if reply.injury_alert:
            await self.send({"type": "injury_alert"})
        if reply.completed:
            await self.send({"type": "done", "reference": self.engine.claim.reference, "claim_id": self.engine.claim.claim_id})
        self.speak_task = asyncio.create_task(self._speak(reply, t_release, stt_ms, nlu_ms))

    async def _speak(self, reply: Reply, t_release: float | None, stt_ms: int, nlu_ms: int) -> None:
        first_audio_sent = False
        for seg in reply.segments:
            self.seq += 1
            seq = self.seq
            await self.send({"type": "agent", "text": seg.text, "lang": seg.lang, "state": reply.state, "seq": seq,
                             "fixed": seg.key is not None})
            if not self.live:
                continue
            started = False
            async for chunk in self.tts.synth(seg.text, seg.lang, cache=seg.key is not None):
                if not started:
                    await self.send({"type": "audio_start", "seq": seq, "sample_rate": settings.tts_sample_rate})
                    started = True
                    if not first_audio_sent and t_release is not None:
                        first_audio_sent = True
                        await self.send({"type": "latency", "first_audio_ms": int((time.perf_counter() - t_release) * 1000),
                                         "stt_ms": stt_ms, "nlu_ms": nlu_ms})
                await self.ws.send_bytes(chunk)
            if started:
                await self.send({"type": "audio_end", "seq": seq})
        if not first_audio_sent and t_release is not None:
            await self.send({"type": "latency", "first_audio_ms": int((time.perf_counter() - t_release) * 1000), "stt_ms": stt_ms, "nlu_ms": nlu_ms})

    async def cleanup(self) -> None:
        await self.stop_speaking()
        if self.stt:
            await self.stt.close()
        for t in list(self._bg):
            t.cancel()
        await self.tts.close()
        try:
            store.save(self.engine.claim.to_dict())
        except Exception:
            pass
