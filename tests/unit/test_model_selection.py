"""Model routing, evidence and paused-review invariants using offline doubles."""

from __future__ import annotations

import json
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import httpx
import pytest
from langgraph.checkpoint.memory import InMemorySaver

from packages.graphs.supplier_review import ReviewExecutionStateError, SupplierReviewWorkflow
from packages.model_gateway.factory import create_model_backend
from packages.model_gateway.ollama import OllamaBackend
from packages.model_gateway.structured import ModelError
from packages.schemas.cases import SupplierCase
from packages.schemas.reviews import EvidenceConfirmation
from packages.settings import ModelProvider, Settings
from scripts.demo import main

_CLAIM = {
    "source_id": "S1",
    "title": "Shared login",
    "severity": "high",
    "summary": "Credentials are shared.",
    "remediation": "Use named accounts.",
    "confidence": "0.75",
}
_ADVICE = {
    "decision": "remediate",
    "rationale": "Review the login policy.",
    "required_actions": ["Use named accounts."],
    "confidence": "0.50",
}


def _answer(prompt: str) -> str:
    data = json.loads(prompt)
    if data["task"] == "synthesize":
        assert data["findings"][0]["summary"] == _CLAIM["summary"]
        assert "evidence_confirmation" in data
        return json.dumps(_ADVICE)
    assert "s3://" not in prompt
    assert len(data["sources"]) == 3
    if data["task"] == "security_review":
        assert "shared credentials" in data["sources"][0]["passage"]
        return json.dumps({"findings": [_CLAIM]})
    return '{"findings":[]}'


def test_demo_is_offline_by_default(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture
) -> None:
    monkeypatch.setenv("MODEL_BACKEND", "openai")
    monkeypatch.delenv("DEMO_PROVIDER", raising=False)
    monkeypatch.delenv("DEMO_MODEL", raising=False)
    assert main() == 0
    result = json.loads(capsys.readouterr().out)
    assert result["review"]["model_backend"] == "deterministic"
    assert result["status"] == "requires_human_review"


def test_ollama_demo_selects_requested_model(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture
) -> None:
    requests = []

    async def post(client: httpx.AsyncClient, url: str, **kwargs: Any) -> httpx.Response:
        body = kwargs["json"]
        assert url == "http://ollama:11434/api/chat"
        assert body["model"] == "chosen:local"
        assert body["format"]["additionalProperties"] is False
        assert body["stream"] is False
        requests.append(body)
        answer = _answer(body["messages"][1]["content"])
        return httpx.Response(
            200,
            request=httpx.Request("POST", url),
            json={"done": True, "message": {"content": answer}},
        )

    monkeypatch.setattr(httpx.AsyncClient, "post", post)
    monkeypatch.setenv("OLLAMA_BASE_URL", "http://ollama:11434/")
    monkeypatch.setenv("DEMO_PROVIDER", "ollama")
    monkeypatch.setenv("DEMO_MODEL", "chosen:local")
    assert main() == 0
    draft = json.loads(capsys.readouterr().out)
    assert len(requests) == 4
    assert draft["model"] == "chosen:local"
    assert draft["status"] == "requires_human_review"
    (finding,) = draft["review"]["findings"]
    assert finding["category"] == "security"
    assert finding["evidence"][0]["quote"] == "Support uses shared credentials."


@pytest.mark.parametrize("provider", ["openai", "litellm", "bedrock"])
async def test_live_provider_override_and_review_context(
    provider: ModelProvider, monkeypatch: pytest.MonkeyPatch, risky_supplier_case: SupplierCase
) -> None:
    client = MagicMock()
    if provider == "bedrock":

        def converse(**kwargs: Any) -> dict[str, Any]:
            assert kwargs["modelId"] == "selected"
            prompt = kwargs["messages"][0]["content"][0]["text"].split("\n\n")[0]
            return {"output": {"message": {"content": [{"text": _answer(prompt)}]}}}

        client.converse.side_effect = converse
        monkeypatch.setattr("boto3.client", lambda *a, **kw: client)
    else:
        module = "openai_responses" if provider == "openai" else "litellm"

        def response(**kwargs: Any) -> SimpleNamespace:
            assert kwargs["model"] == "selected"
            assert kwargs["text"]["format"]["strict"]
            return SimpleNamespace(output_text=_answer(kwargs["input"]))

        client.responses.create = AsyncMock(side_effect=response)
        monkeypatch.setattr(f"packages.model_gateway.{module}.AsyncOpenAI", lambda **kw: client)
    settings = Settings(model_backend=provider, openai_api_key="test-placeholder", _env_file=None)
    backend = create_model_backend(settings, model="selected")
    result = await SupplierReviewWorkflow(backend).run(risky_supplier_case)
    assert result.recommendation.decision.value == "remediate"
    assert result.findings[0].confidence == 0.75
    assert result.findings[0].evidence[0].source_uri == risky_supplier_case.documents[0].source_uri


@pytest.mark.parametrize(
    "override", [{"source_id": "absent"}, {"confidence": "2"}, {"quote": "fake"}]
)
async def test_invalid_live_evidence_stops_the_review(
    monkeypatch: pytest.MonkeyPatch, override: dict[str, str], risky_supplier_case: SupplierCase
) -> None:
    answer = json.dumps({"findings": [{**_CLAIM, **override}]})
    monkeypatch.setattr(OllamaBackend, "_complete", AsyncMock(return_value=answer))
    backend = create_model_backend(Settings(model_backend="ollama", _env_file=None))
    with pytest.raises(ModelError, match="invalid data"):
        await SupplierReviewWorkflow(backend).run(risky_supplier_case)


async def test_paused_review_pins_model_and_forwards_confirmation(
    monkeypatch: pytest.MonkeyPatch, risky_supplier_case: SupplierCase
) -> None:
    calls = []

    async def complete(self: Any, request: Any) -> str:
        calls.append(request.task)
        if request.task == "synthesize":
            assert json.loads(request.user_prompt)["evidence_confirmation"]["comment"] == "Reviewed"
            assert "approve" not in request.response_schema["$defs"]["Decision"]["enum"]
        return _answer(request.user_prompt)

    monkeypatch.setattr(OllamaBackend, "_complete", complete)
    checkpoints = InMemorySaver()
    settings = Settings(model_backend="ollama", ollama_model="first", _env_file=None)
    first = SupplierReviewWorkflow(create_model_backend(settings), checkpoints)
    second = SupplierReviewWorkflow(create_model_backend(settings, model="second"), checkpoints)
    key = uuid4()
    paused = await first.start(
        risky_supplier_case, execution_id=key, require_evidence_confirmation=True
    )
    assert paused.interrupt is not None
    quote = paused.interrupt.findings[0].evidence[0].quote
    assert quote == risky_supplier_case.documents[0].content
    confirmation = EvidenceConfirmation.model_validate(
        {"decision": "confirm", "comment": "Reviewed"}
    )
    with pytest.raises(ReviewExecutionStateError, match="model changed"):
        await second.resume(risky_supplier_case, key, confirmation)
    assert len(calls) == 3
    completed = await first.resume(risky_supplier_case, key, confirmation)
    assert completed.result is not None
    assert len(calls) == 4


async def test_local_model_limits(risky_supplier_case: SupplierCase) -> None:
    settings = Settings(model_backend="ollama", _env_file=None)
    with pytest.raises(ValueError):
        create_model_backend(settings, model="qwen:cloud")
    risky_supplier_case.documents[0].content = "a" * 6001
    with pytest.raises(ModelError, match="6000 bytes"):
        await SupplierReviewWorkflow(create_model_backend(settings)).run(risky_supplier_case)


def test_no_silent_fallback_or_private_error_details(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture
) -> None:
    monkeypatch.setenv("DEMO_PROVIDER", "ollama")
    monkeypatch.setattr(
        httpx.AsyncClient, "post", AsyncMock(side_effect=httpx.ConnectError("SECRET"))
    )
    assert main() == 1
    output = capsys.readouterr()
    assert not output.out and "SECRET" not in output.err
