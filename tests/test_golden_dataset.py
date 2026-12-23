import hashlib
import json
from pathlib import Path

import pdfplumber

from backend.services.purchase_order_extraction import PurchaseOrderExtraction


ROOT = Path(__file__).resolve().parents[1]
DATASET_ROOT = ROOT / "data" / "golden" / "purchase_orders"
PDF_DIR = DATASET_ROOT / "pdf"
EXPECTED_DIR = DATASET_ROOT / "expected"
MANIFEST_PATH = DATASET_ROOT / "manifest.json"


def load_manifest():
    return json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))


def calculate_sha256(path):
    digest = hashlib.sha256()

    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)

    return digest.hexdigest()


def test_golden_dataset_contains_exactly_twenty_cases():
    manifest = load_manifest()

    assert manifest["case_count"] == 20
    assert len(manifest["cases"]) == 20
    assert len(list(PDF_DIR.glob("*.pdf"))) == 20
    assert len(list(EXPECTED_DIR.glob("*.json"))) == 20


def test_every_golden_pdf_has_a_valid_expected_extraction():
    manifest = load_manifest()

    for case in manifest["cases"]:
        expected_path = ROOT / case["expected"]
        expected = json.loads(expected_path.read_text(encoding="utf-8"))

        assert expected["case_id"] == case["case_id"]

        extraction = PurchaseOrderExtraction.model_validate(
            expected["expected_extraction"]
        )

        assert extraction.customer_po_number
        assert extraction.currency
        assert extraction.line_items


def test_every_golden_pdf_contains_readable_purchase_order_text():
    manifest = load_manifest()

    for case in manifest["cases"]:
        pdf_path = ROOT / case["pdf"]

        with pdfplumber.open(pdf_path) as pdf:
            extracted_text = "\n".join(
                page.extract_text() or "" for page in pdf.pages
            )

        assert extracted_text.strip()
        assert case["case_id"].replace("PO-GOLD-", "GB-PO-") in extracted_text


def test_golden_dataset_hashes_match_manifest():
    manifest = load_manifest()

    for case in manifest["cases"]:
        pdf_path = ROOT / case["pdf"]
        expected_path = ROOT / case["expected"]

        assert calculate_sha256(pdf_path) == case["pdf_sha256"]
        assert calculate_sha256(expected_path) == case["expected_sha256"]


def test_golden_dataset_contains_all_four_layouts():
    manifest = load_manifest()

    layouts = {case["layout"] for case in manifest["cases"]}

    assert layouts == {"classic", "compact", "table", "narrative"}


def test_golden_dataset_contains_required_business_scenarios():
    manifest = load_manifest()

    scenarios = {case["scenario"] for case in manifest["cases"]}

    assert {
        "clean_order",
        "short_product_name",
        "missing_size",
        "unavailable_product",
        "quantity_exceeds_stock",
        "price_below_erp_price",
        "duplicate_po",
        "new_customer",
    }.issubset(scenarios)


def test_missing_delivery_date_is_preserved_as_null():
    manifest = load_manifest()

    for case in manifest["cases"]:
        expected = json.loads(
            (ROOT / case["expected"]).read_text(encoding="utf-8")
        )

        if case["scenario"] in {
            "missing_delivery_date",
            "missing_delivery_date_multiple_lines",
        }:
            assert expected["expected_extraction"]["delivery_date"] is None


def test_synthetic_business_context_is_separate_from_extraction():
    manifest = load_manifest()

    for case in manifest["cases"]:
        expected = json.loads(
            (ROOT / case["expected"]).read_text(encoding="utf-8")
        )

        assert "business_context" in expected["evaluation"]
        assert "business_context" not in expected["expected_extraction"]
