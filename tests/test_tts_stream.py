import asyncio
import base64
import json

from app.services import gnani_tts


class FakeWS:
    """Mimics Timbre: every request yields start, audio..., complete(data), complete('Streaming completed')."""

    def __init__(self):
        self.queue: list[str] = []

    async def send(self, raw):
        text = json.loads(raw)["text"]
        pcm = base64.b64encode(text.encode().ljust(8, b"\0")[:8]).decode()
        self.queue += [json.dumps({"type": "start"}),
                       json.dumps({"type": "audio", "data": {"audio": pcm}}),
                       json.dumps({"type": "complete", "data": {"audio": "", "is_final": True}}),
                       json.dumps({"type": "complete", "message": "Streaming completed"})]

    async def recv(self):
        return self.queue.pop(0)

    async def close(self):
        pass


def test_each_request_gets_its_own_audio(monkeypatch, tmp_path):
    monkeypatch.setattr(gnani_tts, "CACHE_DIR", tmp_path)
    monkeypatch.setattr(gnani_tts.settings.__class__, "gnani_api_key", property(lambda self: "k"), raising=False)
    s = gnani_tts.TtsSession()
    s._ws = FakeWS()

    async def collect(text):
        return b"".join([c async for c in s.synth(text, "hi")])

    async def main():
        return [await collect(t) for t in ("AAAAAAAA", "BBBBBBBB", "CCCCCCCC")]

    a, b, c = asyncio.run(main())
    assert a == b"AAAAAAAA" and b == b"BBBBBBBB" and c == b"CCCCCCCC"
