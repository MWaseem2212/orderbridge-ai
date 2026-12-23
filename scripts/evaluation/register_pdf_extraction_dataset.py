import json
import os
from pathlib import Path

import pdfplumber
from langsmith import Client

from backend.core.config import settings


PROJECT_ROOT = Path(__file__).resolve().parents[2]
EXPECTED_DIR = PROJECT_ROOT / "data" / "golden" / "purchase_orders" / "expected"
PDF_DIR = PROJECT_ROOT / "data" / "golden" / "purchase_orders" / "pdf"

DATASET_NAME = "OrderBridge-PDF-Extraction-Golden-v1"
EXPECTED_CASE_COUNT = 20


def load_cases() -> list[dict]:
    expected_files = sorted(EXPECTED_DIR.glob("*.json"))

    if len(expected_files) != EXPECTED_CASE_COUNT:
        raise RuntimeError(
            f"Expected {EXPECTED_CASE_COUNT} JSON files; "
            f"found {len(expected_files)}."
        )

    cases = []

    for expected_path in expected_files:
        pdf_path = PDF_DIR / f"{expected_path.stem}.pdf"

        if not pdf_path.is_file():
            raise FileNotFoundError(pdf_path)

        payload = json.loads(expected_path.read_text(encoding="utf-8"))
        expected = payload.get("expected_extraction", payload)

        if not isinstance(expected, dict):
            raise ValueError(f"Invalid expected extraction: {expected_path.name}")

        if not isinstance(expected.get("line_items"), list):
            raise ValueError(f"Missing line_items: {expected_path.name}")

        with pdfplumber.open(pdf_path) as pdf:
            document_text = "\n".join(
                page.extract_text() or "" for page in pdf.pages
            ).strip()

        if not document_text:
            raise ValueError(f"No readable PDF text: {pdf_path.name}")

        if len(document_text) > 30000:
            raise ValueError(
                f"PDF text exceeds the production extraction limit: "
                f"{pdf_path.name}"
            )

        evaluation = payload.get("evaluation", {})

        cases.append(
            {
                "inputs": {"document_text": document_text},
                "outputs": expected,
                "metadata": {
                    "case_id": expected_path.stem,
                    "scenario": str(evaluation.get("scenario", "unspecified")),
                    "layout": str(evaluation.get("layout", "unspecified")),
                    "description": str(evaluation.get("description", "")),
                    "synthetic": True,
                },
            }
        )

    return cases


def main() -> None:
    # Importing project settings loads the project's .env file.
    if not os.environ.get("LANGSMITH_API_KEY"):
        raise RuntimeError("LANGSMITH_API_KEY is not configured.")

    _ = settings.app_name

    cases = load_cases()
    client = Client()

    datasets = list(client.list_datasets(dataset_name=DATASET_NAME))

    if len(datasets) > 1:
        raise RuntimeError(
            f"Multiple datasets named {DATASET_NAME!r} were found."
        )

    if datasets:
        dataset = datasets[0]
        existing_examples = list(
            client.list_examples(dataset_id=dataset.id)
        )

        existing_case_ids = [
            (example.metadata or {}).get("case_id")
            for example in existing_examples
        ]

        if len(existing_case_ids) != len(set(existing_case_ids)):
            raise RuntimeError("Duplicate case IDs already exist in the dataset.")

        if any(not case_id for case_id in existing_case_ids):
            raise RuntimeError(
                "Existing dataset contains examples without case_id metadata."
            )

        expected_ids = {case["metadata"]["case_id"] for case in cases}
        existing_ids = set(existing_case_ids)

        unexpected_ids = existing_ids - expected_ids

        if unexpected_ids:
            raise RuntimeError(
                f"Unexpected existing dataset cases: {sorted(unexpected_ids)}"
            )

        missing_ids = expected_ids - existing_ids
        examples_to_create = [
            case for case in cases
            if case["metadata"]["case_id"] in missing_ids
        ]

        if not examples_to_create:
            print("Dataset already contains all 20 golden examples.")
            print("Dataset:", dataset.name)
            print("Example count:", len(existing_examples))
            return

    else:
        dataset = client.create_dataset(
            dataset_name=DATASET_NAME,
            description=(
                "Twenty synthetic purchase-order PDF examples with "
                "ground-truth structured extraction outputs. "
                "Digital PDFs only; this dataset does not measure scanned-PDF OCR."
            ),
        )
        examples_to_create = cases

    client.create_examples(
        dataset_id=dataset.id,
        examples=examples_to_create,
    )

    final_examples = list(client.list_examples(dataset_id=dataset.id))

    if len(final_examples) != EXPECTED_CASE_COUNT:
        raise RuntimeError(
            f"Dataset verification failed: expected {EXPECTED_CASE_COUNT}, "
            f"found {len(final_examples)}."
        )

    print("LangSmith dataset registration successful.")
    print("Dataset:", dataset.name)
    print("Examples:", len(final_examples))
    print("Synthetic examples only: True")


if __name__ == "__main__":
    main()
