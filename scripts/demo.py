"""Run a synthetic review through the selected provider, outside the approval service."""

from __future__ import annotations

import asyncio
import json
import os
import sys
from datetime import UTC, datetime
from typing import cast
from uuid import uuid4

from packages.graphs.supplier_review import SupplierReviewWorkflow
from packages.model_gateway.factory import create_model_backend
from packages.model_gateway.structured import ModelError
from packages.schemas.cases import CaseStatus, DocumentInput, SupplierCase
from packages.settings import ModelProvider, Settings


async def _demo() -> None:
    now = datetime.now(UTC)
    case = SupplierCase(
        id=uuid4(),
        tenant_id="demo",
        status=CaseStatus.NEW,
        created_at=now,
        updated_at=now,
        supplier_name="Northstar Analytics (synthetic)",
        description="Example supplier for a draft review.",
        documents=[
            DocumentInput(
                title="Security questionnaire", content="Support uses shared credentials."
            ),
            DocumentInput(title="Contract", content="The customer accepts unlimited liability."),
            DocumentInput(
                title="Financial statement", content="A going concern uncertainty exists."
            ),
        ],
    )
    settings = Settings(
        model_backend=cast(ModelProvider, os.getenv("DEMO_PROVIDER", "deterministic"))
    )
    backend = create_model_backend(settings, model=os.getenv("DEMO_MODEL") or None)
    result = await SupplierReviewWorkflow(backend).run(case)
    print(
        json.dumps(
            {
                "status": "requires_human_review",
                "model": getattr(backend, "model", None),
                "review": result.model_dump(mode="json"),
            },
            indent=2,
        )
    )


def main() -> int:
    """Run the example without creating proposals or executing tools."""
    try:
        asyncio.run(_demo())
    except ModelError as exc:
        print(f"Review failed: {exc}", file=sys.stderr)
        return 1
    except Exception:
        print("Demo failed. Check PROVIDER, MODEL and the provider settings.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
