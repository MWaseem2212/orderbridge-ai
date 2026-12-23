import asyncio
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

from backend.core.config import settings
from backend.services.pdf_extraction import extract_pdf_text
from langsmith import Client


PROJECT = os.getenv(
    "LANGSMITH_PROJECT",
    "OrderBridge-AI-Development",
)

PDF_PATH = Path("data/golden/purchase_orders/pdf/PO-GOLD-001.pdf")


async def main() -> None:
    if not os.getenv("LANGSMITH_API_KEY"):
        raise RuntimeError("LANGSMITH_API_KEY is not configured.")

    if not PDF_PATH.is_file():
        raise FileNotFoundError(f"Golden PDF not found: {PDF_PATH}")

    # This synthetic digital PDF uses embedded text extraction.
    # No Groq model call is required.
    extracted_text = extract_pdf_text(PDF_PATH)

    if not extracted_text.strip():
        raise RuntimeError("Synthetic PDF extraction returned empty text.")

    client = Client(hide_inputs=True, hide_outputs=True)
    project = await client.aread_project(project_name=PROJECT)

    matching_run = None
    cutoff = datetime.now(timezone.utc) - timedelta(minutes=10)

    async for run in client.runs.query(
        project_ids=[str(project.id)],
        is_root=True,
        min_start_time=cutoff,
        page_size=100,
        selects=["ID", "NAME", "STATUS", "EXTRA", "TAGS"],
    ):
        if run.name == "orderbridge-pdf-text-extraction":
            matching_run = run
            break

    if matching_run is None:
        raise RuntimeError("New PDF extraction trace was not found.")

    extra = matching_run.extra or {}
    metadata = extra.get("metadata", {})
    tags = matching_run.tags or []

    expected_metadata = {
        "service": "orderbridge-ai",
        "environment": settings.app_env,
        "component": "pdf_extraction",
    }

    for key, expected_value in expected_metadata.items():
        actual_value = metadata.get(key)
        if actual_value != expected_value:
            raise RuntimeError(
                f"Trace metadata mismatch for {key}: "
                f"expected {expected_value!r}, got {actual_value!r}"
            )
        print(f"[PASS] metadata.{key}")

    for tag in ("orderbridge-ai", "ai-operation", "pdf_extraction"):
        if tag not in tags:
            raise RuntimeError(f"Expected LangSmith tag missing: {tag}")
        print(f"[PASS] tag: {tag}")

    print("[PASS] New PDF extraction trace found")
    print("[PASS] LangSmith metadata and tags verified")
    print("Project:", PROJECT)
    print("Trace status:", matching_run.status)


if __name__ == "__main__":
    asyncio.run(main())
