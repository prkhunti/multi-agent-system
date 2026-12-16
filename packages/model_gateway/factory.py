"""Model backend construction."""

from __future__ import annotations

from packages.model_gateway.base import ModelBackend
from packages.model_gateway.bedrock_converse import BedrockConverseBackend
from packages.model_gateway.deterministic import DeterministicBackend
from packages.model_gateway.litellm import LiteLLMBackend
from packages.model_gateway.ollama import OllamaBackend
from packages.model_gateway.openai_responses import OpenAIResponsesBackend
from packages.settings import Settings


def create_model_backend(settings: Settings, *, model: str | None = None) -> ModelBackend:
    """Construct the configured model backend."""
    if model is not None and (not model.strip() or settings.model_backend == "deterministic"):
        raise ValueError("Select a model provider and a nonempty model name")
    if settings.model_backend == "ollama":
        return OllamaBackend(
            base_url=settings.ollama_base_url, model=model or settings.ollama_model
        )
    if settings.model_backend == "openai":
        return OpenAIResponsesBackend(
            api_key=settings.openai_api_key,
            model=model or settings.openai_model,
        )
    if settings.model_backend == "bedrock":
        return BedrockConverseBackend(
            region=settings.aws_region,
            model_id=model or settings.bedrock_model_id,
        )
    if settings.model_backend == "litellm":
        return LiteLLMBackend(
            base_url=settings.litellm_base_url,
            api_key=settings.litellm_api_key,
            model_alias=model or settings.model_alias,
        )
    return DeterministicBackend()
