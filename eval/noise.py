"""Traffic-noise generation and SNR mixing (numpy).

If eval/noise/traffic.wav exists (any sample rate, mono or stereo) it is used; otherwise a
synthetic roadside bed is generated: brown noise + engine rumble + intermittent horns.
Drop a real roadside recording into eval/noise/traffic.wav for the most honest numbers.
"""
from __future__ import annotations

import wave
from pathlib import Path

import numpy as np

SR = 16000
NOISE_FILE = Path(__file__).resolve().parent / "noise" / "traffic.wav"


def _load_wav(path: Path) -> np.ndarray:
    with wave.open(str(path), "rb") as w:
        rate, ch, width = w.getframerate(), w.getnchannels(), w.getsampwidth()
        raw = w.readframes(w.getnframes())
    if width != 2:
        raise ValueError("traffic.wav must be 16-bit PCM")
    x = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768
    if ch > 1:
        x = x.reshape(-1, ch).mean(axis=1)
    if rate != SR:
        n = int(len(x) * SR / rate)
        x = np.interp(np.linspace(0, len(x) - 1, n), np.arange(len(x)), x).astype(np.float32)
    return x


def synthetic_traffic(seconds: float = 60.0, seed: int = 7) -> np.ndarray:
    rng = np.random.default_rng(seed)
    n = int(seconds * SR)
    t = np.arange(n) / SR
    brown = np.cumsum(rng.normal(0, 1, n)).astype(np.float32)
    brown -= np.convolve(brown, np.ones(4000) / 4000, mode="same")  # remove drift
    brown /= np.abs(brown).max() + 1e-9
    rumble = sum(np.sin(2 * np.pi * f * t + rng.uniform(0, 6)) * (0.5 + 0.5 * np.sin(2 * np.pi * rng.uniform(0.05, 0.3) * t))
                 for f in (42, 67, 95, 118)) / 4
    horns = np.zeros(n, dtype=np.float32)
    for start in rng.uniform(0, seconds - 1, int(seconds / 6)):
        s, e = int(start * SR), int((start + rng.uniform(0.25, 0.8)) * SR)
        f = rng.choice([392.0, 466.0, 523.0])
        seg = t[s:e]
        horns[s:e] += 0.6 * (np.sign(np.sin(2 * np.pi * f * seg)) * 0.5 + np.sin(2 * np.pi * f * 1.26 * seg) * 0.5)
    hiss = rng.normal(0, 0.15, n)
    x = 0.55 * brown + 0.35 * rumble + 0.25 * horns + hiss
    return (x / (np.abs(x).max() + 1e-9)).astype(np.float32)


_BED: np.ndarray | None = None


def noise_bed() -> np.ndarray:
    global _BED
    if _BED is None:
        _BED = _load_wav(NOISE_FILE) if NOISE_FILE.exists() else synthetic_traffic()
    return _BED


def mix(speech_pcm16: bytes, snr_db: float | None, offset: int = 0) -> bytes:
    """Mix PCM16 16 kHz speech with traffic noise at the given SNR (None = clean)."""
    s = np.frombuffer(speech_pcm16, dtype=np.int16).astype(np.float32) / 32768
    if snr_db is None or len(s) == 0:
        return speech_pcm16
    bed = noise_bed()
    start = offset % max(1, len(bed) - len(s))
    nz = np.resize(bed[start:], len(s)) if len(bed) - start < len(s) else bed[start:start + len(s)]
    ps = np.mean(s ** 2) + 1e-12
    pn = np.mean(nz ** 2) + 1e-12
    nz = nz * np.sqrt(ps / (pn * 10 ** (snr_db / 10)))
    y = s + nz
    peak = np.abs(y).max()
    if peak > 0.99:
        y = y * (0.99 / peak)
    return (y * 32767).astype(np.int16).tobytes()
