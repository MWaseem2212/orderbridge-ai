import asyncio
import os
from datetime import datetime, timedelta, timezone

from backend.core.config import settings
from langsmith import Client

PROJECT = os.environ.get(
    "LANGSMITH_PROJECT",
    "OrderBridge-AI-Development",
)

EXPECTED_ROOTS = {
    "orderbridge-pdf-text-extraction",
    "orderbridge-purchase-order-extraction",
    "orderbridge-product-matching-agent",
}

EXPECTED_TOOLS = {
    "get_erpnext_customers",
    "get_erpnext_sales_items",
}


async def main():
    if not os.environ.get("LANGSMITH_API_KEY"):
        raise RuntimeError("LANGSMITH_API_KEY is not configured.")

    client = Client(hide_inputs=True, hide_outputs=True)

    project = await client.aread_project(project_name=PROJECT)
    project_id = str(project.id)

    print("LangSmith project:", PROJECT)
    print("Project ID:", project_id)

    search_start = datetime.now(timezone.utc) - timedelta(days=7)

    print("\n========== ROOT TRACE VERIFICATION ==========")

    successful_names = set()

    async for run in client.runs.query(
        project_ids=[project_id],
        is_root=True,
        has_error=False,
        min_start_time=search_start,
        page_size=100,
        selects=["ID", "NAME", "STATUS"],
    ):
        if run.status == "success" and run.name in EXPECTED_ROOTS:
            successful_names.add(run.name)

    for name in sorted(EXPECTED_ROOTS):
        print(
            "[PASS]" if name in successful_names else "[FAIL]",
            name,
        )

    missing = EXPECTED_ROOTS - successful_names

    if missing:
        raise RuntimeError(
            "Missing successful service traces: "
            + ", ".join(sorted(missing))
        )

    print("\n========== PRODUCT MATCHING TOOL TRACES ==========")

    observed_tools = set()

    async for run in client.runs.query(
        project_ids=[project_id],
        is_root=False,
        has_error=False,
        min_start_time=search_start,
        page_size=100,
        selects=["ID", "NAME", "STATUS"],
    ):
        if run.status == "success" and run.name in EXPECTED_TOOLS:
            observed_tools.add(run.name)

        if EXPECTED_TOOLS.issubset(observed_tools):
            break

    for name in sorted(EXPECTED_TOOLS):
        print(
            "[PASS]" if name in observed_tools else "[INFO]",
            name,
        )

    print("\n========== FINAL SUMMARY ==========")
    print("Successful service traces:", len(successful_names), "/ 3")
    print("Observed tool traces:", len(observed_tools), "/ 2")
    print("Project:", PROJECT)
    print("Trace verification completed.")


if __name__ == "__main__":
    asyncio.run(main())
