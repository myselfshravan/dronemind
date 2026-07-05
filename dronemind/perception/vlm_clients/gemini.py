"""Gemini VLM client (reference provider).

Needs the 'vlm' extra (`uv sync --extra vlm`) and GEMINI_API_KEY in the env.
Lazily imported so nothing here loads unless a VLM is actually enabled.
"""

from __future__ import annotations

import os

import cv2
import numpy as np

from dronemind.perception.vlm_clients.base import VlmClient

_DEFAULT_MODEL = "gemini-2.0-flash"


class GeminiClient(VlmClient):
    def __init__(self, model: str = "") -> None:
        try:
            from google import genai
        except ImportError as e:  # pragma: no cover - env-dependent
            raise ImportError("Gemini needs the 'vlm' extra: `uv sync --extra vlm`") from e

        api_key = os.environ.get("GEMINI_API_KEY")
        if not api_key:
            raise RuntimeError("set GEMINI_API_KEY to use the Gemini VLM client")

        self._genai = genai
        self._client = genai.Client(api_key=api_key)
        self._model = model or _DEFAULT_MODEL

    def describe(self, image_bgr: np.ndarray, prompt: str) -> str:
        ok, buf = cv2.imencode(".jpg", image_bgr)
        if not ok:
            raise RuntimeError("failed to JPEG-encode frame for VLM")
        part = self._genai.types.Part.from_bytes(
            data=buf.tobytes(), mime_type="image/jpeg"
        )
        resp = self._client.models.generate_content(
            model=self._model, contents=[prompt, part]
        )
        return (resp.text or "").strip()
