"""Pluggable natural Kannada TTS engine.

Providers (selected via TTS_PROVIDER env var; default "auto"):
  - "gemini"     : Google AI Studio Gemini TTS (gemini-3.8-flash-tts)
  - "elevenlabs" : ElevenLabs REST API (eleven_v3 — supports Kannada)
  - "sarvam"     : Sarvam AI Bulbul TTS (native kn-IN Indian voices)
  - "edge"       : Free Microsoft Edge Neural TTS fallback (no API key needed)

In "auto" mode, picks the first configured API key:
  GEMINI_API_KEY -> ELEVENLABS_API_KEY (+ ELEVENLABS_VOICE_ID) -> SARVAM_API_KEY -> edge
"""

from __future__ import annotations

import asyncio
import base64
import hashlib
import re
import time
import wave
from pathlib import Path

import edge_tts
import requests

import config


def resolve_provider() -> str:
    requested = (config.TTS_PROVIDER or "auto").strip().lower()
    if requested != "auto":
        return requested
    if config.GEMINI_API_KEY:
        return "gemini"
    if config.ELEVENLABS_API_KEY and config.ELEVENLABS_VOICE_ID:
        return "elevenlabs"
    if config.SARVAM_API_KEY:
        return "sarvam"
    return "edge"


def _write_pcm_as_wav(pcm_bytes: bytes, out_path: Path, sample_rate: int = 24000, channels: int = 1) -> None:
    if pcm_bytes[:4] == b"RIFF":
        out_path.write_bytes(pcm_bytes)
        return
    with wave.open(str(out_path), "wb") as wf:
        wf.setnchannels(channels)
        wf.setsampwidth(2)  # 16-bit signed LE PCM
        wf.setframerate(sample_rate)
        wf.writeframes(pcm_bytes)


def pick_gemini_voice(voice_seed: str = "") -> str:
    voices = getattr(config, "GEMINI_TTS_VOICES", None) or [config.GEMINI_TTS_VOICE]
    if not voice_seed or len(voices) == 1:
        return voices[0]
    idx = int(hashlib.sha1(voice_seed.encode("utf-8")).hexdigest(), 16) % len(voices)
    return voices[idx]


def _synthesize_gemini(text: str, out_base: Path, voice_seed: str = "") -> Path:
    if not config.GEMINI_API_KEY:
        raise RuntimeError("GEMINI_API_KEY is not set.")

    preferred_voice = pick_gemini_voice(voice_seed)
    voices_to_try = [preferred_voice]
    fb_voice = getattr(config, "GEMINI_TTS_FALLBACK_VOICE", "Orus")
    if fb_voice and fb_voice not in voices_to_try:
        voices_to_try.append(fb_voice)

    models_to_try = [config.GEMINI_TTS_MODEL]
    fb_model = getattr(config, "GEMINI_TTS_FALLBACK_MODEL", "")
    if fb_model and fb_model not in models_to_try:
        models_to_try.append(fb_model)

    headers = {
        "x-goog-api-key": config.GEMINI_API_KEY,
        "Content-Type": "application/json",
    }

    last_err = ""
    data = None
    for voice_name in voices_to_try:
        # IMPORTANT: gemini-3.8-flash-tts reads contents.parts[].text VERBATIM!
        # Pass ONLY the pure Kannada narration (no English style instructions!)
        payload = {
            "contents": [
                {
                    "role": "user",
                    "parts": [{"text": text}],
                }
            ],
            "generationConfig": {
                "responseModalities": ["AUDIO"],
                "speechConfig": {
                    "voiceConfig": {
                        "prebuiltVoiceConfig": {
                            "voiceName": voice_name,
                        }
                    }
                },
            },
        }
        for model_name in models_to_try:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent"
            for attempt in range(3):
                resp = requests.post(url, json=payload, headers=headers, timeout=90)
                if resp.status_code == 200:
                    data = resp.json()
                    print(f"[tts:gemini] Used model={model_name}, voice={voice_name}")
                    break
                last_err = f"{model_name}/{voice_name} -> {resp.status_code}: {resp.text[:220]}"
                print(f"[tts:gemini] Attempt {attempt + 1} failed ({last_err})")
                if resp.status_code == 429 and attempt < 2:
                    wait_s = 14 * (attempt + 1)
                    print(f"[tts:gemini] Waiting {wait_s}s to keep consistent voice={voice_name}...")
                    time.sleep(wait_s)
                    continue
                break
            if data is not None:
                break
        if data is not None:
            break

    if data is None:
        print(f"[tts:gemini] All Gemini TTS models failed; falling back to edge-tts. ({last_err})")
        return _synthesize_edge(text, out_base)

    parts = data.get("candidates", [{}])[0].get("content", {}).get("parts", [])
    inline = next((p["inlineData"] for p in parts if "inlineData" in p), None)
    if not inline:
        print("[tts:gemini] Empty audio payload; falling back to edge-tts.")
        return _synthesize_edge(text, out_base)

    mime = inline.get("mimeType", "audio/l16; rate=24000; channels=1")
    raw_audio = base64.b64decode(inline["data"])

    rate_m = re.search(r"rate=(\d+)", mime, re.I)
    ch_m = re.search(r"channels=(\d+)", mime, re.I)
    sample_rate = int(rate_m.group(1)) if rate_m else 24000
    channels = int(ch_m.group(1)) if ch_m else 1

    out_path = out_base.with_suffix(".wav")
    if "mpeg" in mime.lower() or "mp3" in mime.lower():
        out_path = out_base.with_suffix(".mp3")
        out_path.write_bytes(raw_audio)
    else:
        _write_pcm_as_wav(raw_audio, out_path, sample_rate=sample_rate, channels=channels)
    return out_path


def _synthesize_elevenlabs(text: str, out_base: Path) -> Path:
    if not config.ELEVENLABS_API_KEY or not config.ELEVENLABS_VOICE_ID:
        raise RuntimeError("ELEVENLABS_API_KEY and ELEVENLABS_VOICE_ID must both be set.")

    url = f"https://api.elevenlabs.io/v1/text-to-speech/{config.ELEVENLABS_VOICE_ID}"
    payload = {
        "text": text,
        "model_id": config.ELEVENLABS_MODEL,
        "voice_settings": {
            "stability": 0.5,
            "similarity_boost": 0.75,
        },
    }
    headers = {
        "xi-api-key": config.ELEVENLABS_API_KEY,
        "Content-Type": "application/json",
        "Accept": "audio/mpeg",
    }
    resp = requests.post(url, json=payload, headers=headers, timeout=90)
    if resp.status_code != 200:
        raise RuntimeError(f"ElevenLabs TTS error {resp.status_code}: {resp.text[:300]}")

    out_path = out_base.with_suffix(".mp3")
    out_path.write_bytes(resp.content)
    return out_path


def _synthesize_sarvam(text: str, out_base: Path) -> Path:
    if not config.SARVAM_API_KEY:
        raise RuntimeError("SARVAM_API_KEY is not set.")

    url = "https://api.sarvam.ai/text-to-speech"
    payload = {
        "text": text,
        "target_language_code": "kn-IN",
        "model": config.SARVAM_TTS_MODEL,
        "pace": 1.0,
        "speech_sample_rate": 24000,
    }
    if config.SARVAM_SPEAKER:
        payload["speaker"] = config.SARVAM_SPEAKER

    headers = {
        "api-subscription-key": config.SARVAM_API_KEY,
        "Content-Type": "application/json",
    }
    resp = requests.post(url, json=payload, headers=headers, timeout=90)
    if resp.status_code != 200:
        raise RuntimeError(f"Sarvam TTS error {resp.status_code}: {resp.text[:300]}")

    audios = resp.json().get("audios") or []
    if not audios:
        raise RuntimeError("Sarvam TTS returned empty audios list.")

    raw_audio = base64.b64decode(audios[0])
    out_path = out_base.with_suffix(".wav")
    if raw_audio[:4] == b"RIFF":
        out_path.write_bytes(raw_audio)
    else:
        _write_pcm_as_wav(raw_audio, out_path, sample_rate=24000, channels=1)
    return out_path


async def _synthesize_edge_async(text: str, out_path: Path) -> None:
    communicate = edge_tts.Communicate(
        text=text,
        voice=config.TTS_VOICE,
        rate=config.TTS_RATE,
    )
    await communicate.save(str(out_path))


def _synthesize_edge(text: str, out_base: Path) -> Path:
    out_path = out_base.with_suffix(".mp3")
    asyncio.run(_synthesize_edge_async(text, out_path))
    return out_path


def synthesize_speech(text: str, out_base: Path, voice_seed: str = "") -> Path:
    """Synthesize Kannada speech with the active TTS provider and return the saved audio path."""
    provider = resolve_provider()
    if provider == "gemini":
        return _synthesize_gemini(text, out_base, voice_seed=voice_seed)
    if provider == "elevenlabs":
        return _synthesize_elevenlabs(text, out_base)
    if provider == "sarvam":
        return _synthesize_sarvam(text, out_base)
    if provider == "edge":
        return _synthesize_edge(text, out_base)
    raise ValueError(f"Unsupported TTS_PROVIDER: {provider}")
