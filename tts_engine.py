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

_GEMINI_QUOTA_EXHAUSTED = False
_MMS_MODEL = None
_MMS_TOKENIZER = None


def is_gemini_quota_exhausted() -> bool:
    return _GEMINI_QUOTA_EXHAUSTED


def pick_edge_voice(voice_seed: str = "") -> str:
    voices = getattr(config, "TTS_VOICES", None) or [config.TTS_VOICE]
    if not voice_seed or len(voices) == 1:
        return voices[0]
    idx = int(hashlib.sha1(voice_seed.encode("utf-8")).hexdigest(), 16) % len(voices)
    return voices[idx]


def _get_mms_kannada():
    global _MMS_MODEL, _MMS_TOKENIZER
    if _MMS_MODEL is None or _MMS_TOKENIZER is None:
        from transformers import AutoTokenizer, VitsModel
        model_id = "facebook/mms-tts-kan"
        print(f"[tts:mms] Loading open-source Kannada VITS model ({model_id})...")
        _MMS_TOKENIZER = AutoTokenizer.from_pretrained(model_id)
        _MMS_MODEL = VitsModel.from_pretrained(model_id)
        _MMS_MODEL.eval()
    return _MMS_MODEL, _MMS_TOKENIZER


def _synthesize_mms_kannada(text: str, out_base: Path) -> Path:
    import numpy as np
    import torch

    model, tokenizer = _get_mms_kannada()
    sr = int(getattr(model.config, "sampling_rate", 16000))
    # Split into natural sentences for cleaner prosody and pause pacing
    sentences = [s.strip() for s in re.split(r"[।\.\!\?\n]+", text) if s.strip()]
    if not sentences:
        sentences = [text.strip() or "ನಮಸ್ಕಾರ"]

    pause = np.zeros(int(sr * 0.16), dtype=np.float32)
    chunks = []
    for sent in sentences:
        # Strip non-Kannada/non-space chars so MMS VITS never gets empty/invalid tokens
        cleaned = re.sub(r"[^\u0C80-\u0CFF\s,]", " ", sent)
        cleaned = re.sub(r"\s+", " ", cleaned).strip()
        if len(cleaned) < 2:
            continue
        inputs = tokenizer(cleaned, return_tensors="pt")
        if inputs["input_ids"].shape[-1] < 2:
            continue
        try:
            with torch.no_grad():
                wav = model(**inputs).waveform.squeeze().cpu().numpy().astype(np.float32)
            if wav.size > 0:
                chunks.append(wav)
                chunks.append(pause)
        except Exception as exc:
            print(f"[tts:mms] Skipping unpronounceable fragment ({exc})")
            continue

    audio = np.concatenate(chunks) if chunks else np.zeros(int(sr * 0.5), dtype=np.float32)
    peak = float(np.max(np.abs(audio))) if audio.size else 1.0
    if peak > 0.98:
        audio = audio * (0.95 / peak)
    pcm = (np.clip(audio, -1.0, 1.0) * 32767.0).astype("<i2").tobytes()

    out_path = out_base.with_suffix(".wav")
    _write_pcm_as_wav(pcm, out_path, sample_rate=sr, channels=1)
    return out_path


def resolve_provider() -> str:
    requested = (config.TTS_PROVIDER or "auto").strip().lower()
    if requested == "auto":
        if config.GEMINI_API_KEY and not _GEMINI_QUOTA_EXHAUSTED:
            return "gemini"
        if config.ELEVENLABS_API_KEY and config.ELEVENLABS_VOICE_ID:
            return "elevenlabs"
        if config.SARVAM_API_KEY:
            return "sarvam"
        return "edge"
    return requested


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


def _synthesize_gemini(text: str, out_base: Path, voice_seed: str = "") -> tuple[Path, bool]:
    """Return (audio_path, used_gemini_ok). Keeps one fast retry so we never waste 20+ mins on 429."""
    if not config.GEMINI_API_KEY:
        raise RuntimeError("GEMINI_API_KEY is not set.")

    preferred_voice = config.GEMINI_TTS_VOICE or "Kore"
    voices_to_try = [preferred_voice]  # Strictly ONE voice — never mix voices mid-video

    headers = {
        "x-goog-api-key": config.GEMINI_API_KEY,
        "Content-Type": "application/json",
    }

    last_err = ""
    data = None
    global _GEMINI_QUOTA_EXHAUSTED
    if not _GEMINI_QUOTA_EXHAUSTED:
        for voice_name in voices_to_try:
            # IMPORTANT: gemini-3.8-flash-tts reads contents.parts[].text VERBATIM!
            payload = {
                "contents": [{"role": "user", "parts": [{"text": text}]}],
                "generationConfig": {
                    "responseModalities": ["AUDIO"],
                    "speechConfig": {
                        "voiceConfig": {
                            "prebuiltVoiceConfig": {"voiceName": voice_name}
                        }
                    },
                },
            }
            models = []
            primary = config.GEMINI_TTS_MODEL
            if primary == "gemini-3.8-flash-tts":
                primary = "gemini-2.5-flash-preview-tts"
            for m in (primary, getattr(config, "GEMINI_TTS_FALLBACK_MODEL", ""), config.GEMINI_TTS_MODEL):
                if m and m not in models:
                    models.append(m)
            for model_name in models:
                url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent"
                for attempt in range(2):
                    try:
                        resp = requests.post(url, json=payload, headers=headers, timeout=60)
                    except requests.RequestException as exc:
                        last_err = f"{model_name}/{voice_name} -> request error: {exc}"
                        print(f"[tts:gemini] Attempt {attempt + 1} failed ({last_err})")
                        if attempt == 0:
                            time.sleep(3)
                            continue
                        break
                    if resp.status_code == 200:
                        data = resp.json()
                        print(f"[tts:gemini] Used model={model_name}, voice={voice_name}")
                        break
                    last_err = f"{model_name}/{voice_name} -> {resp.status_code}: {resp.text[:180]}"
                    print(f"[tts:gemini] Attempt {attempt + 1} failed ({last_err})")
                    if resp.status_code == 429 and attempt == 0:
                        time.sleep(10)
                        continue
                    break
                if data is not None:
                    break
            if data is not None:
                break

    if data is None:
        if "429" in last_err or "quota" in last_err.lower() or "403" in last_err or "401" in last_err:
            _GEMINI_QUOTA_EXHAUSTED = True
        if config.SARVAM_API_KEY:
            print(f"[tts:gemini] Falling back to natural Sarvam AI TTS ({last_err})")
            return _synthesize_sarvam(text, out_base), False
        chosen_edge = pick_edge_voice(voice_seed)
        print(
            f"[tts:gemini] Quota/API unavailable ({last_err or 'cached 429'}); "
            f"falling back to free unlimited neural Kannada edge-tts ({chosen_edge})."
        )
        return _synthesize_edge(text, out_base, voice_seed=voice_seed), False

    parts = data.get("candidates", [{}])[0].get("content", {}).get("parts", [])
    inline = next((p["inlineData"] for p in parts if "inlineData" in p), None)
    if not inline:
        chosen_edge = pick_edge_voice(voice_seed)
        print(f"[tts:gemini] Empty audio payload; falling back to free neural Kannada edge-tts ({chosen_edge}).")
        return _synthesize_edge(text, out_base, voice_seed=voice_seed), False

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
    return out_path, True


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


async def _synthesize_edge_async(text: str, out_path: Path, voice: str) -> None:
    communicate = edge_tts.Communicate(
        text=text,
        voice=voice,
        rate=config.TTS_RATE,
    )
    await communicate.save(str(out_path))


def _synthesize_edge(text: str, out_base: Path, voice_seed: str = "") -> Path:
    voice = pick_edge_voice(voice_seed)
    out_path = out_base.with_suffix(".mp3")
    last_exc = None
    for attempt in range(3):
        try:
            asyncio.run(_synthesize_edge_async(text, out_path, voice=voice))
            if out_path.exists() and out_path.stat().st_size > 1024:
                return out_path
            raise RuntimeError("edge-tts produced empty audio file.")
        except Exception as exc:
            last_exc = exc
            print(f"[tts:edge] Attempt {attempt + 1} failed ({voice}): {exc}")
            if attempt < 2:
                time.sleep(2.0 * (attempt + 1))
    raise RuntimeError(f"edge-tts failed after 3 attempts ({voice}): {last_exc}")


def synthesize_speech(text: str, out_base: Path, voice_seed: str = "", force_provider: str = "") -> Path:
    """Synthesize Kannada speech with the active TTS provider and return the saved audio path."""
    provider = (force_provider or resolve_provider()).strip().lower()
    if provider == "gemini":
        path, _ = _synthesize_gemini(text, out_base, voice_seed=voice_seed)
        return path
    if provider == "elevenlabs":
        return _synthesize_elevenlabs(text, out_base)
    if provider == "sarvam":
        return _synthesize_sarvam(text, out_base)
    if provider == "mms":
        return _synthesize_mms_kannada(text, out_base)
    if provider == "edge":
        return _synthesize_edge(text, out_base, voice_seed=voice_seed)
    raise ValueError(f"Unsupported TTS_PROVIDER: {provider}")
