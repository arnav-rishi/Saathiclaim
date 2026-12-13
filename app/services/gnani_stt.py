"""Gnani Prisma v3.0 speech-to-text.

Streaming: wss://api.vachana.ai/stt/v3/stream  (config in upgrade headers, 1024-byte PCM16 frames,
{"type":"commit"} to flush). One stream per push-to-talk turn.
Fallback: POST /stt/v3 (multipart WAV) with the buffered audio of the same turn.
"""
from __future__ import annotations

import asyncio
import io
import json
import logging
import time
import wave
from dataclasses import dataclass

import httpx
import websockets

from ..config import settings

log = logging.getLogger("claimvoice.stt")

FRAME_BYTES = 1024
SAMPLE_RATE = 16000


@dataclass
class SttResult:
    text: str
    language: str | None  # BCP-47 like hi-IN
    latency_ms: int
    source: str            # stream | rest | none


def stream_language(language: str) -> str:
    """The streaming endpoint accepts exactly ONE locale (verified live: 'hi-IN,en-IN' is rejected there),
    so use the first entry of the list. REST keeps the full list as a hint."""
    return language.split(",")[0].strip()


def stt_language_param(session_lang: str | None) -> str:
    """indic-auto until the language is locked; then '<lang>-IN,en-IN' so English words survive code-mix
    (REST). For streaming, stream_language() reduces this to a single locale; format=codemix keeps English
    words in Latin script anyway."""
    if not session_lang:
        return "indic-auto"
    if session_lang == "en":
        return "en-IN,hi-IN"
    return f"{session_lang}-IN,en-IN"


def _headers(language: str) -> dict[str, str]:
    return {
        "x-api-key-id": settings.gnani_api_key,
        "language_code": language,
        "model": settings.stt_model,          # default server-side is v2.5 -> always set explicitly
        "x-sample-rate": str(SAMPLE_RATE),
        "format": settings.stt_format,
        "x-min-silence-ms": "700",            # IDs are spoken with pauses; don't cut segments too eagerly
        "x-idle-timeout-sec": "60",
    }


def pcm_to_wav(pcm: bytes, rate: int = SAMPLE_RATE) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(pcm)
    return buf.getvalue()


class SttStream:
    """One push-to-talk turn. Feed PCM16 16 kHz bytes with send(); call finish() on release."""

    def __init__(self, language: str) -> None:
        self.language = language
        self.buffer = bytearray()        # whole turn (for REST fallback), capped
        self._pending = bytearray()      # not yet framed
        self._queue: asyncio.Queue[bytes | None] = asyncio.Queue()
        self._texts: list[str] = []
        self._detected: str | None = None
        self._ws = None
        self._open_ok = asyncio.Event()
        self._failed = False
        self._last_event = ""
        self._speech_open = False
        self._transcript_evt = asyncio.Event()
        self._tasks: list[asyncio.Task] = []
        self.max_bytes = int(settings.max_turn_audio_s * SAMPLE_RATE * 2)
        self.on_partial = None  # optional async callback(text)

    async def start(self) -> None:
        if not settings.gnani_api_key:
            self._failed = True
            return
        self._tasks.append(asyncio.create_task(self._run()))

    async def _run(self) -> None:
        url = settings.gnani_base_url.replace("https://", "wss://").replace("http://", "ws://") + "/stt/v3/stream"
        try:
            async with websockets.connect(url, additional_headers=_headers(stream_language(self.language)), open_timeout=5, max_size=2**20) as ws:
                self._ws = ws
                self._open_ok.set()
                reader = asyncio.create_task(self._reader(ws))
                while True:
                    frame = await self._queue.get()
                    if frame is None:
                        break
                    await ws.send(frame)
                await ws.send(json.dumps({"type": "commit"}))
                await reader
        except Exception as e:  # network / handshake errors -> REST fallback
            log.warning("stt stream failed: %s", type(e).__name__)
            self._failed = True
            self._open_ok.set()
            self._transcript_evt.set()

    async def _reader(self, ws) -> None:
        try:
            async for raw in ws:
                if isinstance(raw, bytes):
                    continue
                msg = json.loads(raw)
                typ = msg.get("type")
                self._last_event = typ or ""
                if typ in ("speech_start", "processing"):
                    self._speech_open = True
                if typ == "transcript":
                    self._speech_open = False
                    txt = (msg.get("text") or "").strip()
                    if txt:
                        self._texts.append(txt)
                        if self.on_partial:
                            await self.on_partial(" ".join(self._texts))
                    if msg.get("detected_language_code"):
                        self._detected = msg["detected_language_code"]
                    self._transcript_evt.set()
                elif typ == "error":
                    log.warning("stt error message: %s", str(msg.get("message"))[:120])
                    self._transcript_evt.set()
        except websockets.ConnectionClosed:
            pass
        finally:
            self._transcript_evt.set()

    async def send(self, data: bytes) -> None:
        if len(self.buffer) + len(data) > self.max_bytes:
            return
        self.buffer.extend(data)
        if self._failed:
            return
        self._pending.extend(data)
        while len(self._pending) >= FRAME_BYTES:
            await self._queue.put(bytes(self._pending[:FRAME_BYTES]))
            del self._pending[:FRAME_BYTES]

    async def finish(self) -> SttResult:
        t0 = time.perf_counter()
        if not self._failed and self._tasks:
            if self._pending:
                await self._queue.put(bytes(self._pending).ljust(FRAME_BYTES, b"\x00"))
                self._pending.clear()
            # ~300 ms of silence helps the VAD close the last segment
            for _ in range(10):
                await self._queue.put(b"\x00" * FRAME_BYTES)
            n_before = len(self._texts)
            self._transcript_evt.clear()
            await self._queue.put(None)  # -> commit
            # If the VAD already closed every segment we only need a short grace period.
            wait_s = 4.0 if self._speech_open else (0.6 if self._texts else 1.5)
            try:
                await asyncio.wait_for(self._transcript_evt.wait(), timeout=wait_s)
                # small grace for a trailing segment
                if len(self._texts) == n_before:
                    await asyncio.sleep(0.15)
                else:
                    await asyncio.sleep(0.1)
            except asyncio.TimeoutError:
                pass
            await self.close()
            if self._texts:
                return SttResult(" ".join(self._texts), self._detected, int((time.perf_counter() - t0) * 1000), "stream")
        else:
            await self.close()
        # REST fallback with the same audio
        if len(self.buffer) < SAMPLE_RATE * 2 * 0.2:
            return SttResult("", None, 0, "none")
        res = await transcribe_rest(bytes(self.buffer), self.language)
        res.latency_ms = int((time.perf_counter() - t0) * 1000)
        return res

    async def close(self) -> None:
        for t in self._tasks:
            if not t.done():
                t.cancel()
        self._tasks.clear()


async def transcribe_rest(pcm: bytes, language: str, sample_rate: int = SAMPLE_RATE) -> SttResult:
    if not settings.gnani_api_key:
        return SttResult("", None, 0, "none")
    t0 = time.perf_counter()
    wav = pcm_to_wav(pcm, sample_rate)
    lang_param = language if "," not in language else language  # REST accepts the same list syntax
    try:
        async with httpx.AsyncClient(timeout=20) as c:
            r = await c.post(
                f"{settings.gnani_base_url}/stt/v3",
                headers={"X-API-Key-ID": settings.gnani_api_key},
                files={"audio_file": ("turn.wav", wav, "audio/wav")},
                data={"model": settings.stt_model, "language_code": lang_param, "format": settings.stt_format},
            )
        if r.status_code != 200:
            log.warning("stt rest http %s", r.status_code)
            return SttResult("", None, 0, "none")
        j = r.json()
        return SttResult((j.get("transcript") or "").strip(), j.get("detected_language_code"),
                         int((time.perf_counter() - t0) * 1000), "rest")
    except (httpx.HTTPError, ValueError) as e:
        log.warning("stt rest failed: %s", type(e).__name__)
        return SttResult("", None, 0, "none")
