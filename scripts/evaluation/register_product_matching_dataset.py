import os

from langsmith import Client

from backend.core.config import settings


DATASET_NAME = "OrderBridge-Product-Matching-Golden-v1"

CUSTOMERS = [
    {
        "name": "CUST-001",
        "customer_name": "Hamza Footwear",
        "customer_type": "Company",
        "disabled": 0,
    },
    {
        "name": "CUST-002",
        "customer_name": "Hamza Footwear Trading",
        "customer_type": "Company",
        "disabled": 0,
    },
    {
        "name": "CUST-003",
        "customer_name": "Lahore Textile House",
        "customer_type": "Company",
        "disabled": 0,
    },
]

ITEMS = [
    {
        "name": "OBT-SHOE-001",
        "item_name": "Men Sports Shoes",
        "description": "Men's casual sports footwear",
        "item_group": "Footwear",
        "stock_uom": "Pair",
        "disabled": 0,
        "is_sales_item": 1,
    },
    {
        "name": "OBT-SHOE-002",
        "item_name": "Men Running Shoes",
        "description": "Men's running and training shoes",
        "item_group": "Footwear",
        "stock_uom": "Pair",
        "disabled": 0,
        "is_sales_item": 1,
    },
    {
        "name": "OBT-BAG-001",
        "item_name": "Cotton Tote Bag",
        "description": "Reusable cotton shopping bag",
        "item_group": "Bags",
        "stock_uom": "Nos",
        "disabled": 0,
        "is_sales_item": 1,
    },
    {
        "name": "OBT-DISABLED-001",
        "item_name": "Disabled Sample Shoe",
        "description": "Disabled item for evaluation",
        "item_group": "Footwear",
        "stock_uom": "Pair",
        "disabled": 1,
        "is_sales_item": 1,
    },
    {
        "name": "OBT-NONSALES-001",
        "item_name": "Internal Packaging Material",
        "description": "Internal use only",
        "item_group": "Packaging",
        "stock_uom": "Nos",
        "disabled": 0,
        "is_sales_item": 0,
    },
]


def build_cases():
    cases = []

    def add(
        case_id,
        customer_name,
        products,
        expected_customer_status,
        expected_customer_code,
        expected_products,
        customers=None,
        items=None,
        scenario="matching",
    ):
        cases.append(
            {
                "inputs": {
                    "purchase_order": {
                        "customer_name": customer_name,
                        "line_items": [
                            {
                                "product_name": product,
                                "quantity": 5,
                            }
                            for product in products
                        ],
                    },
                    "synthetic_catalog": {
                        "customers": CUSTOMERS if customers is None else customers,
                        "items": ITEMS if items is None else items,
                    },
                },
                "outputs": {
                    "customer_status": expected_customer_status,
                    "customer_name": expected_customer_code,
                    "line_items": [
                        {
                            "status": status,
                            "item_name": item_code,
                        }
                        for status, item_code in expected_products
                    ],
                },
                "metadata": {
                    "case_id": case_id,
                    "scenario": scenario,
                    "synthetic": True,
                },
            }
        )

    add("PM-001", "Hamza Footwear", ["Men Sports Shoes"],
        "matched", "CUST-001", [("matched", "OBT-SHOE-001")], scenario="exact_match")

    add("PM-002", "Hamza Footwear", ["Men's casual sports footwear"],
        "matched", "CUST-001", [("matched", "OBT-SHOE-001")], scenario="description_match")

    add("PM-003", None, ["Cotton Tote Bag"],
        "not_provided", None, [("matched", "OBT-BAG-001")], scenario="missing_customer")

    add("PM-004", "Unknown Trading Company", ["Cotton Tote Bag"],
        "unmatched", None, [("matched", "OBT-BAG-001")], scenario="unknown_customer")

    add("PM-005", "Hamza", ["Cotton Tote Bag"],
        "review_required", None, [("matched", "OBT-BAG-001")], scenario="ambiguous_customer")

    add("PM-006", "Hamza Footwear", ["Unlisted Industrial Machine"],
        "matched", "CUST-001", [("unmatched", None)], scenario="unavailable_product")

    add("PM-007", "Hamza Footwear", ["Sports footwear"],
        "matched", "CUST-001", [("review_required", None)], scenario="ambiguous_product")

    add("PM-008", "Lahore Textile House",
        ["Cotton Tote Bag", "Men Sports Shoes"],
        "matched", "CUST-003",
        [("matched", "OBT-BAG-001"), ("matched", "OBT-SHOE-001")],
        scenario="multiple_products")

    add("PM-009", "Hamza Footwear",
        ["Men Sports Shoes", "Unlisted Product"],
        "matched", "CUST-001",
        [("matched", "OBT-SHOE-001"), ("unmatched", None)],
        scenario="mixed_product_results")

    add("PM-010", "Hamza Footwear", ["Disabled Sample Shoe"],
        "matched", "CUST-001", [("unmatched", None)],
        items=[ITEMS[0], ITEMS[3]], scenario="disabled_item")

    add("PM-011", "Hamza Footwear", ["Internal Packaging Material"],
        "matched", "CUST-001", [("unmatched", None)],
        items=[ITEMS[0], ITEMS[4]], scenario="non_sales_item")

    add("PM-012", "Disabled Customer", ["Men Sports Shoes"],
        "unmatched", None, [("matched", "OBT-SHOE-001")],
        customers=[
            {"name": "CUST-DISABLED", "customer_name": "Disabled Customer", "disabled": 1}
        ], scenario="disabled_customer")

    add("PM-013", "No Such Customer", ["Men Sports Shoes"],
        "unmatched", None, [("matched", "OBT-SHOE-001")],
        customers=[], scenario="empty_customer_catalog")

    add("PM-014", "Hamza Footwear", ["Men Sports Shoes"],
        "matched", "CUST-001", [("unmatched", None)],
        items=[], scenario="empty_item_catalog")

    add("PM-015", "Lahore Textile House",
        ["Cotton Tote Bag", "Men Running Shoes", "Men Sports Shoes"],
        "matched", "CUST-003",
        [
            ("matched", "OBT-BAG-001"),
            ("matched", "OBT-SHOE-002"),
            ("matched", "OBT-SHOE-001"),
        ], scenario="three_line_order")

    add("PM-016", "   ", ["Cotton Tote Bag"],
        "not_provided", None, [("matched", "OBT-BAG-001")],
        scenario="blank_customer")

    add("PM-017", "Hamza Footwear", ["OBT-SHOE-001"],
        "matched", "CUST-001", [("matched", "OBT-SHOE-001")],
        scenario="exact_item_code")

    add("PM-018", "Lahore Textile House",
        ["Reusable cotton shopping bag"],
        "matched", "CUST-003", [("matched", "OBT-BAG-001")],
        scenario="semantic_description")

    add("PM-019", "Hamza Footwear", ["Men's running and training shoes"],
        "matched", "CUST-001", [("matched", "OBT-SHOE-002")],
        scenario="detailed_description")

    add("PM-020", "Unknown Company", ["Unknown Product"],
        "unmatched", None, [("unmatched", None)],
        scenario="both_unmatched")

    return cases


def main():
    if not os.environ.get("LANGSMITH_API_KEY"):
        raise RuntimeError("LANGSMITH_API_KEY is not configured.")

    _ = settings.app_name
    cases = build_cases()

    if len(cases) != 20:
        raise RuntimeError("Expected exactly 20 matching examples.")

    client = Client(hide_inputs=True, hide_outputs=True)
    datasets = list(client.list_datasets(dataset_name=DATASET_NAME))

    if len(datasets) > 1:
        raise RuntimeError("Duplicate matching datasets found.")

    if datasets:
        dataset = datasets[0]
        existing = list(client.list_examples(dataset_id=dataset.id))

        existing_ids = [
            (example.metadata or {}).get("case_id")
            for example in existing
        ]

        if len(existing_ids) != len(set(existing_ids)):
            raise RuntimeError("Duplicate matching case IDs found.")

        expected_ids = {case["metadata"]["case_id"] for case in cases}
        existing_ids = set(existing_ids)

        if existing_ids - expected_ids:
            raise RuntimeError("Unexpected cases found in matching dataset.")

        missing = expected_ids - existing_ids
        pending = [
            case for case in cases
            if case["metadata"]["case_id"] in missing
        ]

        if pending:
            client.create_examples(
                dataset_id=dataset.id,
                examples=pending,
            )
    else:
        dataset = client.create_dataset(
            dataset_name=DATASET_NAME,
            description=(
                "Twenty synthetic ERPNext customer and sales-item matching "
                "scenarios. No production ERPNext records are used."
            ),
        )
        client.create_examples(
            dataset_id=dataset.id,
            examples=cases,
        )

    final_examples = list(client.list_examples(dataset_id=dataset.id))

    if len(final_examples) != 20:
        raise RuntimeError(
            f"Dataset verification failed: {len(final_examples)} examples."
        )

    print("Product matching dataset registered and verified.")
    print("Dataset:", DATASET_NAME)
    print("Examples:", len(final_examples))
    print("Synthetic only: True")


if __name__ == "__main__":
    main()
