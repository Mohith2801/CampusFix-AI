"""Thin wrapper around the OpenAI API (chat for understanding, Whisper for STT).

Every function raises LLMError on failure; the conversation layer decides how to
degrade. Swap providers by re-implementing extract(), phrase() and transcribe().
"""
from __future__ import annotations

import json
import os
from functools import lru_cache
from pathlib import Path

PROMPT_DIR = Path(__file__).resolve().parent.parent / "prompts"


class LLMError(Exception):
    pass


@lru_cache(maxsize=None)
def load_prompt(name: str) -> str:
    return (PROMPT_DIR / name).read_text(encoding="utf-8")


def _client():
    key = os.getenv("OPENAI_API_KEY")
    if not key:
        raise LLMError("OPENAI_API_KEY is not set")
    try:
        from openai import OpenAI
    except ImportError as exc:
        raise LLMError("openai package not installed") from exc
    return OpenAI(api_key=key, timeout=20, max_retries=1)


def extract(user_text: str, snapshot: dict, history: list) -> dict:
    """One LLM call per turn: structured understanding of the student's message."""
    payload = {
        "conversation_state": snapshot,
        "recent_history": [{"role": r, "text": t} for r, t in history],
        "user_message": user_text,
    }
    try:
        resp = _client().chat.completions.create(
            model=os.getenv("LLM_MODEL", "gpt-4o-mini"),
            messages=[
                {"role": "system", "content": load_prompt("system_prompt.txt")},
                {"role": "user", "content": json.dumps(payload, ensure_ascii=False)},
            ],
            response_format={"type": "json_object"},
            temperature=0,
        )
        return json.loads(resp.choices[0].message.content)
    except LLMError:
        raise
    except Exception as exc:
        raise LLMError(f"extract failed: {exc}") from exc


def phrase(directive: dict, lang: str) -> str:
    """Ask the LLM to phrase a follow-up question naturally. Facts are NOT delegated."""
    language = "Telugu (use Telugu script)" if lang == "te" else "English"
    try:
        resp = _client().chat.completions.create(
            model=os.getenv("LLM_MODEL", "gpt-4o-mini"),
            messages=[
                {"role": "system", "content": load_prompt("phrase_prompt.txt")},
                {"role": "user", "content": json.dumps(
                    {"reply_language": language, "directive": directive}, ensure_ascii=False)},
            ],
            temperature=0.3,
            max_tokens=120,
        )
        text = (resp.choices[0].message.content or "").strip()
    except LLMError:
        raise
    except Exception as exc:
        raise LLMError(f"phrase failed: {exc}") from exc
    if not text or len(text) > 400:
        raise LLMError("unusable phrasing")
    return text


def transcribe(audio_bytes: bytes, language_hint: str | None = None) -> str:
    try:
        kwargs = {
            "model": os.getenv("STT_MODEL", "whisper-1"),
            "file": ("speech.wav", audio_bytes, "audio/wav"),
            "prompt": "Campus hostel complaint. Words like room, block, fan, AC, WiFi, water, "
                      "mess, ticket, CF. Telugu and English mixed.",
        }
        if language_hint:
            kwargs["language"] = language_hint
        return _client().audio.transcriptions.create(**kwargs).text.strip()
    except LLMError:
        raise
    except Exception as exc:
        raise LLMError(f"transcription failed: {exc}") from exc
