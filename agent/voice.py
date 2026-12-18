"""Speech in / speech out. Failures degrade to text; they never crash the app."""
from __future__ import annotations

import io
import re
from typing import Optional

from agent import llm


class VoiceError(Exception):
    pass


def transcribe(audio_bytes: bytes, language_hint: Optional[str] = None) -> str:
    if not audio_bytes or len(audio_bytes) < 1000:
        raise VoiceError("The recording was empty or too short.")
    try:
        return llm.transcribe(audio_bytes, language_hint)
    except llm.LLMError as exc:
        raise VoiceError(str(exc)) from exc


def speakable(text: str) -> str:
    """Spell ticket IDs digit by digit so TTS doesn't read CF-1004 as 'one thousand four'."""
    return re.sub(r"\bCF-(\d+)\b", lambda m: "C F " + " ".join(m.group(1)), text)


def synthesize(text: str, lang: str = "en") -> Optional[bytes]:
    """Return MP3 bytes, or None if TTS is unavailable (the text is still shown)."""
    try:
        from gtts import gTTS
        buf = io.BytesIO()
        if lang == "te":
            gTTS(text=speakable(text), lang="te").write_to_fp(buf)
        else:
            gTTS(text=speakable(text), lang="en", tld="co.in").write_to_fp(buf)
        return buf.getvalue()
    except Exception:
        return None
