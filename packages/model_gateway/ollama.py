"""Native Ollama chat with schema-constrained responses."""

from __future__ import annotations

import httpx

from packages.model_gateway.base import ModelRequest
from packages.model_gateway.structured import ModelError, StructuredBackend


class OllamaBackend(StructuredBackend):
    """Run a local instruction model with no API key."""

    name = "ollama"

    def __init__(self, *, base_url: str, model: str) -> None:
        if not model.strip() or model.strip().lower().endswith(("-cloud", ":cloud")):
            raise ValueError("Choose a local Ollama model tag")
        self._url = base_url.rstrip("/") + "/api/chat"
        self.model = model

    async def _complete(self, request: ModelRequest) -> str:
        # Bound input conservatively to reserve output space in the local context.
        if len(request.user_prompt.encode("utf-8")) > 6000:
            raise ModelError("Ollama input exceeds 6000 bytes. Supply shorter excerpts.")
        async with httpx.AsyncClient(timeout=300, trust_env=False) as client:
            response = await client.post(
                self._url,
                json={
                    "model": self.model,
                    "stream": False,
                    "think": False,
                    "messages": [
                        {"role": "system", "content": request.system_prompt},
                        {"role": "user", "content": request.user_prompt},
                    ],
                    "format": request.response_schema,
                    "options": {"temperature": 0, "num_ctx": 8192, "num_predict": 1024},
                },
            )
            if response.status_code == 404:
                raise ModelError("Ollama model unavailable. Check the tag and run ollama pull.")
            response.raise_for_status()
            body = response.json()
            if not body.get("done") or body.get("done_reason") == "length":
                raise ModelError("Incomplete Ollama response")
            return str(body["message"]["content"])
