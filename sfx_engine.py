"""Pure-Python copyright-free audio & brand SFX generator (zero external assets required).

Creates recognizable Karnataka Jobs Hub channel branding sounds:
  - intro_chime.wav  : Signature warm ascending broadcast chord for every video intro
  - whoosh.wav       : Smooth filtered air sweep for slide transitions
  - pop.wav          : Soft UI pop/tick cue for key job highlights
  - bell_ding.wav    : Bright notification bell chime for Subscribe / Outro CTA
  - bgm_bed.wav      : Gentle low-energy ambient pad (if assets/brand_bgm.mp3 not supplied)
"""

from __future__ import annotations

import math
import random
import struct
import wave
from pathlib import Path
from typing import List

SAMPLE_RATE = 44100


def _write_wav(path: Path, samples: List[float], volume: float = 0.85) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    peak = max((abs(s) for s in samples), default=1.0) or 1.0
    scale = (32767.0 * volume) / max(peak, 1.0)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        frames = bytearray()
        for s in samples:
            v = int(max(-32767, min(32767, s * scale)))
            frames += struct.pack("<h", v)
        wf.writeframes(frames)
    return path


def generate_intro_chime(path: Path) -> Path:
    """Warm ascending broadcast logo chime (C5 -> E5 -> G5 -> C6 chord shimmer, ~2.2s)."""
    dur = 2.2
    n = int(SAMPLE_RATE * dur)
    samples = [0.0] * n
    notes = [
        (0.00, 523.25, 0.90),  # C5
        (0.14, 659.25, 0.95),  # E5
        (0.28, 783.99, 1.05),  # G5
        (0.42, 1046.50, 1.45), # C6
        (0.42, 261.63, 1.50),  # C4 bass warmth
    ]
    for start_t, freq, length in notes:
        s0 = int(start_t * SAMPLE_RATE)
        s_len = int(length * SAMPLE_RATE)
        for i in range(s_len):
            idx = s0 + i
            if idx >= n:
                break
            t = i / SAMPLE_RATE
            env = min(1.0, t / 0.018) * math.exp(-t * 2.6)
            val = (
                math.sin(2 * math.pi * freq * t)
                + 0.35 * math.sin(2 * math.pi * freq * 2 * t)
                + 0.12 * math.sin(2 * math.pi * freq * 3 * t)
            )
            samples[idx] += env * val * 0.38
    return _write_wav(path, samples, volume=0.72)


def generate_whoosh(path: Path) -> Path:
    """Smooth slide-transition whoosh (band-shaped noise sweep, ~0.48s)."""
    rng = random.Random(42)
    dur = 0.48
    n = int(SAMPLE_RATE * dur)
    samples = [0.0] * n
    prev = 0.0
    for i in range(n):
        p = i / n
        env = math.sin(math.pi * p) ** 1.6
        alpha = 0.04 + 0.32 * math.sin(math.pi * p)
        white = rng.uniform(-1.0, 1.0)
        prev = prev + alpha * (white - prev)
        samples[i] = prev * env
    return _write_wav(path, samples, volume=0.38)


def generate_pop(path: Path) -> Path:
    """Crisp soft UI notification pop (~0.12s)."""
    dur = 0.12
    n = int(SAMPLE_RATE * dur)
    samples = [0.0] * n
    for i in range(n):
        t = i / SAMPLE_RATE
        freq = 920.0 - 460.0 * (t / dur)
        env = min(1.0, t / 0.005) * math.exp(-t * 34.0)
        samples[i] = math.sin(2 * math.pi * freq * t) * env
    return _write_wav(path, samples, volume=0.35)


def generate_bell_ding(path: Path) -> Path:
    """Bright YouTube notification bell ding (~1.1s)."""
    dur = 1.1
    n = int(SAMPLE_RATE * dur)
    samples = [0.0] * n
    partials = [(1760.0, 1.0, 4.2), (2637.0, 0.45, 5.5), (3520.0, 0.25, 7.0)]
    for i in range(n):
        t = i / SAMPLE_RATE
        val = sum(amp * math.sin(2 * math.pi * f * t) * math.exp(-t * dec) for f, amp, dec in partials)
        env = min(1.0, t / 0.006)
        samples[i] = env * val
    return _write_wav(path, samples, volume=0.52)


def generate_ambient_bed(path: Path, duration_sec: float = 16.0, style_seed: str = "") -> Path:
    """Upgraded modern corporate-news harmonic pulse bed (4 rotating original copyright-free styles)."""
    import hashlib

    palettes = [
        # 0: Classic Cmaj broadcast news pulse
        [(0.0, (130.81, 196.00, 261.63, 329.63), 523.25), (4.0, (110.00, 164.81, 220.00, 261.63), 440.00), (8.0, (174.61, 220.00, 261.63, 349.23), 523.25), (12.0, (146.83, 196.00, 246.94, 293.66), 587.33)],
        # 1: Gmaj uplifting career alert
        [(0.0, (196.00, 246.94, 293.66, 392.00), 587.33), (4.0, (164.81, 196.00, 246.94, 329.63), 493.88), (8.0, (130.81, 164.81, 196.00, 261.63), 523.25), (12.0, (146.83, 185.00, 220.00, 293.66), 587.33)],
        # 2: D minor urgent breaking update
        [(0.0, (146.83, 174.61, 220.00, 293.66), 587.33), (4.0, (116.54, 146.83, 174.61, 233.08), 466.16), (8.0, (130.81, 164.81, 196.00, 261.63), 523.25), (12.0, (110.00, 164.81, 220.00, 261.63), 440.00)],
        # 3: Fmaj warm informative guide
        [(0.0, (174.61, 220.00, 261.63, 349.23), 523.25), (4.0, (146.83, 174.61, 220.00, 293.66), 440.00), (8.0, (116.54, 146.83, 174.61, 233.08), 466.16), (12.0, (130.81, 196.00, 261.63, 329.63), 523.25)],
    ]
    p_idx = int(hashlib.sha1(style_seed.encode("utf-8")).hexdigest(), 16) % len(palettes) if style_seed else 0
    chords = palettes[p_idx]
    bpms = (2, 2, 2, 3)  # pulses per second (120 / 120 / 120 / 180 subtle rhythm variation)
    n = int(SAMPLE_RATE * duration_sec)
    samples = [0.0] * n
    seg_len = int(4.0 * SAMPLE_RATE)
    beat_len = max(1, SAMPLE_RATE // bpms[p_idx])
    for start_t, freqs, arp_freq in chords:
        s0 = int(start_t * SAMPLE_RATE)
        for i in range(seg_len):
            idx = s0 + i
            if idx >= n:
                break
            p = i / seg_len
            pad_env = math.sin(math.pi * p) ** 0.6
            t = idx / SAMPLE_RATE
            pad = sum(math.sin(2 * math.pi * f * t) for f in freqs) / len(freqs)
            bass = 0.28 * math.sin(2 * math.pi * (freqs[0] * 0.5) * t)
            bt = (i % beat_len) / SAMPLE_RATE
            pluck_env = math.exp(-bt * 12.0) * min(1.0, bt / 0.008)
            pluck_pitch = arp_freq * (1.0 if ((i // beat_len) % 2 == 0) else 0.75)
            pluck = 0.16 * pluck_env * math.sin(2 * math.pi * pluck_pitch * t)
            samples[idx] = pad * pad_env * 0.72 + bass * pad_env + pluck
    return _write_wav(path, samples, volume=0.30)


def ensure_sfx_pack(sfx_dir: Path, style_seed: str = "") -> dict[str, Path]:
    """Generate copyright-free branding SFX: identical intro chime + per-video rotating BGM."""
    import hashlib

    bgm_idx = int(hashlib.sha1(style_seed.encode("utf-8")).hexdigest(), 16) % 4 if style_seed else 0
    files = {
        "intro": sfx_dir / "intro_chime.wav",
        "whoosh": sfx_dir / "whoosh.wav",
        "pop": sfx_dir / "pop.wav",
        "bell": sfx_dir / "bell_ding.wav",
        "bgm": sfx_dir / f"bgm_bed_{bgm_idx}.wav",
    }
    if not files["intro"].exists():
        generate_intro_chime(files["intro"])
    if not files["whoosh"].exists():
        generate_whoosh(files["whoosh"])
    if not files["pop"].exists():
        generate_pop(files["pop"])
    if not files["bell"].exists():
        generate_bell_ding(files["bell"])
    if not files["bgm"].exists():
        generate_ambient_bed(files["bgm"], style_seed=style_seed)
    return files
