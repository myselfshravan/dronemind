"""VlmClient seam: a single-image description call, one provider per file.

T1 ships the interface + a factory; concrete providers are drop-ins (they need
the 'vlm' extra and an API key). Adding one = a new file implementing
`describe` and a branch in `build_vlm_client`.
"""

from __future__ import annotations

from abc import ABC, abstractmethod

import numpy as np

from dronemind.config import VlmConfig


class VlmClient(ABC):
    @abstractmethod
    def describe(self, image_bgr: np.ndarray, prompt: str) -> str:
        """Return a short natural-language description of the image."""


def build_vlm_client(cfg: VlmConfig) -> VlmClient:
    provider = cfg.provider.lower()
    if provider == "gemini":
        from dronemind.perception.vlm_clients.gemini import GeminiClient

        return GeminiClient(cfg.model)
    # gpt / claude land here as sibling modules when wired.
    raise NotImplementedError(
        f"VLM provider {provider!r} not wired yet. "
        "Implement dronemind/perception/vlm_clients/<provider>.py and register it here."
    )
