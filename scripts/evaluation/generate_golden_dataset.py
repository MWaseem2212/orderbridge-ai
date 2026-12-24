import hashlib
import json
from datetime import date
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas


ROOT = Path(__file__).resolve().parents[2]
DATASET_ROOT = ROOT / "data" / "golden" / "purchase_orders"
PDF_DIR = DATASET_ROOT / "pdf"
EXPECTED_DIR = DATASET_ROOT / "expected"

LAYOUTS = ("classic", "compact", "table", "narrative")


def line(product, quantity, unit_price, line_total):
    return {
        "product_name": product,
        "quantity": quantity,
        "unit_price": unit_price,
        "line_total": line_total,
    }


def order(
    number,
    customer,
    po_date,
    delivery_date,
    currency,
    items,
    scenario,
    layout,
    description,
    business_context=None,
):
    total = sum(item["line_total"] for item in items)

    return {
        "id": f"PO-GOLD-{number:03d}",
        "customer_name": customer,
        "customer_po_number": f"GB-PO-{number:03d}",
        "po_date": po_date,
        "delivery_date": delivery_date,
        "currency": currency,
        "total_amount": total,
        "line_items": items,
        "scenario": scenario,
        "layout": layout,
        "description": description,
        "business_context": business_context or {},
    }


CASES = [
    order(1, "Apex Footwear", "2026-10-01", "2026-10-20", "PKR",
          [line("Mens Sports Shoes", 10, 4500, 45000),
           line("Womens Casual Shoes", 5, 3800, 19000)],
          "clean_order", LAYOUTS[0], "Standard order with two products."),

    order(2, "Blue Star Traders", "2026-10-02", "2026-10-25", "PKR",
          [line("Kids School Shoes", 20, 2500, 50000)],
          "clean_order", LAYOUTS[1], "Single-line order."),

    order(3, "Crescent Retail", "2026-10-03", "2026-10-28", "PKR",
          [line("Mens Formal Shoes", 8, 5200, 41600),
           line("Leather Belts", 12, 900, 10800),
           line("Wallets", 10, 1200, 12000)],
          "multiple_line_items", LAYOUTS[2], "Three-line order."),

    order(4, "Delta Shoe House", "2026-10-04", None, "PKR",
          [line("Running Shoes Black", 6, 6000, 36000)],
          "missing_delivery_date", LAYOUTS[3],
          "Delivery date is intentionally absent."),

    order(5, "Eastern Distributors", "2026-10-05", "2026-10-30", "USD",
          [line("Canvas Sneakers", 15, 25, 375)],
          "foreign_currency", LAYOUTS[0],
          "Order using USD instead of PKR."),

    order(6, "Falcon Fashion", "2026-10-06", "2026-11-01", "PKR",
          [line("Mens Sports Shoes - Black - Size 42", 7, 4500, 31500)],
          "detailed_product_description", LAYOUTS[1],
          "Product description includes colour and size."),

    order(7, "Galaxy Footwear", "2026-10-07", "2026-11-02", "PKR",
          [line("Kala Formal 42", 4, 5200, 20800)],
          "short_product_name", LAYOUTS[2],
          "Informal shortened product description."),

    order(8, "Horizon Stores", "2026-10-08", "2026-11-03", "PKR",
          [line("Womens Casual Shoes Size 38", 9, 3800, 34200),
           line("Womens Casual Shoes Size 39", 6, 3800, 22800)],
          "size_variations", LAYOUTS[3],
          "Similar products with different sizes."),

    order(9, "Indus Shoe Centre", "2026-10-09", "2026-11-04", "PKR",
          [line("Mens Formal Shoes", 5, 5200, 26000)],
          "missing_size", LAYOUTS[0],
          "No size is specified in the product description."),

    order(10, "Jade Trading", "2026-10-10", "2026-11-05", "PKR",
          [line("Premium Orthopedic Walking Shoes", 3, 8500, 25500)],
          "unavailable_product", LAYOUTS[1],
          "Product deliberately absent from the synthetic catalogue.",
          {"catalog_status": "not_available"}),

    order(11, "Kohinoor Retail", "2026-10-11", "2026-11-06", "PKR",
          [line("Kids School Shoes", 50, 2500, 125000)],
          "quantity_exceeds_stock", LAYOUTS[2],
          "Requested quantity exceeds synthetic stock.",
          {"synthetic_available_stock": 20, "requested_quantity": 50}),

    order(12, "Liberty Shoes", "2026-10-12", "2026-11-07", "PKR",
          [line("Mens Sports Shoes", 10, 1000, 10000)],
          "price_below_erp_price", LAYOUTS[3],
          "PDF price is deliberately lower than the synthetic catalogue price.",
          {"synthetic_catalogue_price": 4500, "pdf_unit_price": 1000}),

    order(13, "Metro Footwear", "2026-10-13", "2026-11-08", "PKR",
          [line("Womens Casual Shoes", 8, 3800, 30400)],
          "duplicate_po", LAYOUTS[0],
          "PO number is reserved as a duplicate evaluation scenario.",
          {"duplicate_reference": "GB-PO-013"}),

    order(14, "New Horizon Traders", "2026-10-14", "2026-11-09", "PKR",
          [line("Mens Sports Shoes", 12, 4500, 54000)],
          "new_customer", LAYOUTS[1],
          "Customer is not present in the synthetic customer catalogue.",
          {"customer_catalog_status": "new_customer"}),

    order(15, "Oakwood Stores", "2026-10-15", "2026-11-10", "PKR",
          [line("Kids School Shoes", 10, 2500, 25000)],
          "missing_customer_contact", LAYOUTS[2],
          "Contact information is not included in the purchase order."),

    order(16, None, "2026-10-16", "2026-11-11", "PKR",
          [line("Mens Formal Shoes", 4, 5200, 20800)],
          "missing_customer_name", LAYOUTS[3],
          "Buyer/customer name is intentionally not provided."),

    order(17, "Pioneer Footwear", "2026-10-17", "2026-11-12", "PKR",
          [line("Leather Sandals", 10, 1800, 18000)],
          "single_line_order", LAYOUTS[0],
          "Simple one-line order with explicit dates."),

    order(18, "Quality Shoe Mart", "2026-10-18", None, "PKR",
          [line("Mens Sports Shoes", 5, 4500, 22500),
           line("Kids School Shoes", 5, 2500, 12500)],
          "missing_delivery_date_multiple_lines", LAYOUTS[1],
          "Multiple items with no delivery date."),

    order(19, "Royal Avenue Traders", "2026-10-19", "2026-11-14", "PKR",
          [line("Womens Casual Shoes", 7, 3800, 26600),
           line("Leather Belts", 7, 900, 6300)],
          "multiple_line_items", LAYOUTS[2],
          "Two products with different unit prices."),

    order(20, "Summit Distribution", "2026-10-20", "2026-11-15", "PKR",
          [line("Mens Sports Shoes Size 41", 11, 4500, 49500),
           line("Mens Sports Shoes Size 42", 9, 4500, 40500),
           line("Kids School Shoes", 10, 2500, 25000)],
          "complex_multi_line_order", LAYOUTS[3],
          "Three lines with similar product descriptions."),
]


def money(value, currency):
    return f"{currency} {value:,.2f}"


def render_pdf(case, destination):
    page = canvas.Canvas(str(destination), pagesize=A4)
    width, height = A4
    layout = case["layout"]

    page.setTitle(f"Purchase Order {case['customer_po_number']}")
    page.setAuthor("Synthetic OrderBridge Evaluation Dataset")

    if layout == "classic":
        page.setFont("Helvetica-Bold", 19)
        page.drawString(48, height - 55, "PURCHASE ORDER")
        page.setFont("Helvetica", 10)
        page.drawString(48, height - 85, "Buyer: " + (case["customer_name"] or "NOT PROVIDED"))
        page.drawString(48, height - 103, "PO Number: " + case["customer_po_number"])
        page.drawString(48, height - 121, "PO Date: " + case["po_date"])
        page.drawString(48, height - 139, "Delivery Date: " + (case["delivery_date"] or "NOT PROVIDED"))

    elif layout == "compact":
        page.setFont("Helvetica-Bold", 16)
        page.drawString(40, height - 48, "PURCHASE ORDER")
        page.setFont("Helvetica", 9)
        page.drawString(40, height - 72, "Customer: " + (case["customer_name"] or "NOT PROVIDED"))
        page.drawString(40, height - 88, "Order Reference: " + case["customer_po_number"])
        page.drawString(40, height - 104, "Order Date: " + case["po_date"])
        page.drawString(40, height - 120, "Required Delivery: " + (case["delivery_date"] or "NOT PROVIDED"))

    elif layout == "table":
        page.setFont("Helvetica-Bold", 18)
        page.drawCentredString(width / 2, height - 55, "PURCHASE ORDER")
        page.setFont("Helvetica", 10)
        page.drawString(45, height - 90, "Customer Name: " + (case["customer_name"] or "NOT PROVIDED"))
        page.drawString(45, height - 108, "PO Number: " + case["customer_po_number"])
        page.drawString(45, height - 126, "PO Date: " + case["po_date"])
        page.drawString(45, height - 144, "Delivery Date: " + (case["delivery_date"] or "NOT PROVIDED"))

    else:
        page.setFont("Helvetica-Bold", 17)
        page.drawString(45, height - 55, "PURCHASE ORDER")
        page.setFont("Helvetica", 10)
        page.drawString(45, height - 88, "Please supply the following goods.")
        page.drawString(45, height - 108, "Sold-to Customer: " + (case["customer_name"] or "NOT PROVIDED"))
        page.drawString(45, height - 126, "Reference Number: " + case["customer_po_number"])
        page.drawString(45, height - 144, "Document Date: " + case["po_date"])
        page.drawString(45, height - 162, "Requested Delivery: " + (case["delivery_date"] or "NOT PROVIDED"))

    page.setFont("Helvetica", 9)
    page.drawString(45, height - 184, "Currency: " + case["currency"])

    table_top = height - 225

    page.setFillColor(colors.HexColor("#E8EEF5"))
    page.rect(40, table_top - 7, width - 80, 22, fill=1, stroke=0)
    page.setFillColor(colors.black)
    page.setFont("Helvetica-Bold", 8)

    columns = [48, 290, 365, 430, 505]
    headings = ["Description", "Quantity", "Unit Price", "Line Total"]

    for x, heading in zip(columns, headings):
        page.drawString(x, table_top, heading)

    page.setFont("Helvetica", 8)
    y = table_top - 25

    for item in case["line_items"]:
        description = item["product_name"]

        if len(description) > 42:
            description = description[:39] + "..."

        page.drawString(columns[0], y, description)
        page.drawRightString(columns[2] - 5, y, str(item["quantity"]))
        page.drawRightString(columns[3] + 75, y, money(item["unit_price"], case["currency"]))
        page.drawRightString(columns[4] + 65, y, money(item["line_total"], case["currency"]))
        y -= 23

    y -= 25
    page.setFont("Helvetica-Bold", 11)
    page.drawRightString(width - 45, y, "Grand Total: " + money(case["total_amount"], case["currency"]))

    page.setFont("Helvetica", 8)
    page.drawString(45, 65, "Synthetic evaluation document - not a real purchase order.")
    page.drawString(45, 52, "This document must not be submitted to ERPNext.")

    page.save()


def sha256(path):
    digest = hashlib.sha256()

    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)

    return digest.hexdigest()


def main():
    PDF_DIR.mkdir(parents=True, exist_ok=True)
    EXPECTED_DIR.mkdir(parents=True, exist_ok=True)

    manifest = {
        "dataset_name": "OrderBridge AI Synthetic Purchase Order Golden Dataset",
        "dataset_version": "1.0.0",
        "created_by": "scripts/evaluation/generate_golden_dataset.py",
        "synthetic_data_only": True,
        "case_count": len(CASES),
        "layouts": list(LAYOUTS),
        "cases": [],
    }

    for case in CASES:
        case_id = case["id"]
        pdf_path = PDF_DIR / f"{case_id}.pdf"
        expected_path = EXPECTED_DIR / f"{case_id}.json"

        render_pdf(case, pdf_path)

        expected = {
            "case_id": case_id,
            "expected_extraction": {
                "customer_name": case["customer_name"],
                "customer_po_number": case["customer_po_number"],
                "po_date": case["po_date"],
                "delivery_date": case["delivery_date"],
                "currency": case["currency"],
                "total_amount": case["total_amount"],
                "line_items": case["line_items"],
                "confidence": 1.0,
                "warnings": [],
            },
            "evaluation": {
                "scenario": case["scenario"],
                "layout": case["layout"],
                "description": case["description"],
                "business_context": case["business_context"],
                "non_scored_extraction_fields": [
                    "confidence",
                    "warnings",
                ],
            },
        }

        expected_json = json.dumps(expected, indent=2, ensure_ascii=False) + "\n"
        expected_path.write_bytes(expected_json.encode("utf-8"))

        manifest["cases"].append({
            "case_id": case_id,
            "scenario": case["scenario"],
            "layout": case["layout"],
            "pdf": str(pdf_path.relative_to(ROOT)).replace("\\", "/"),
            "expected": str(expected_path.relative_to(ROOT)).replace("\\", "/"),
            "pdf_sha256": sha256(pdf_path),
            "expected_sha256": sha256(expected_path),
        })

    manifest_path = DATASET_ROOT / "manifest.json"

    manifest_json = json.dumps(manifest, indent=2, ensure_ascii=False) + "\n"
    manifest_path.write_bytes(manifest_json.encode("utf-8"))

    print(f"Generated PDF files: {len(list(PDF_DIR.glob('*.pdf')))}")
    print(f"Generated expected JSON files: {len(list(EXPECTED_DIR.glob('*.json')))}")
    print(f"Layouts: {', '.join(LAYOUTS)}")
    print(f"Manifest: {manifest_path.relative_to(ROOT)}")
    print("Dataset generation completed.")


if __name__ == "__main__":
    main()
