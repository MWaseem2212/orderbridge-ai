import json

from langchain_core.messages import ToolMessage

from backend.services import product_matching_agent


CUSTOMER = {
    "name": "CUST-001",
    "customer_name": "Hamza Footwear",
    "disabled": 0,
}

ITEM = {
    "name": "OBT-SHOE-001",
    "item_name": "Men's Sports Shoes",
    "is_sales_item": 1,
    "disabled": 0,
}

PURCHASE_ORDER = {
    "customer_name": "Hamza Footwear",
    "line_items": [
        {
            "product_name": "Men Sports Shoes",
            "quantity": 10,
        }
    ],
}


class FakeGraph:
    def __init__(self, result):
        self.result = result

    def invoke(self, *args, **kwargs):
        return self.result


def make_agent_result(
    customer_status="matched",
    product_status="matched",
    customer=CUSTOMER,
    item=ITEM,
    include_customer_catalog=True,
    include_item_catalog=True,
    line_items=None,
):
    messages = []

    if include_customer_catalog:
        messages.append(
            ToolMessage(
                content=json.dumps([CUSTOMER]),
                tool_call_id="customer-call",
                name="get_erpnext_customers",
            )
        )

    if include_item_catalog:
        messages.append(
            ToolMessage(
                content=json.dumps([ITEM]),
                tool_call_id="item-call",
                name="get_erpnext_sales_items",
            )
        )

    decisions = line_items if line_items is not None else [
        {
            "status": product_status,
            "confidence": 0.95,
            "match_method": "agent_reasoning",
            "matched_item": item,
            "candidates": [item] if item else [],
            "reasoning": "Product evidence.",
        }
    ]

    return {
        "messages": messages,
        "result": {
            "customer": {
                "status": customer_status,
                "confidence": 0.95,
                "matched_customer": customer,
                "candidates": [customer] if customer else [],
                "reasoning": "Customer evidence.",
            },
            "line_items": decisions,
        },
    }


def patch_graph(monkeypatch, result):
    monkeypatch.setattr(
        product_matching_agent,
        "build_matching_graph",
        lambda: FakeGraph(result),
    )


def test_agent_accepts_and_returns_canonical_erpnext_records(monkeypatch):
    patch_graph(monkeypatch, make_agent_result())

    result = product_matching_agent.invoke_product_matching_agent(
        PURCHASE_ORDER
    )

    assert result["customer"]["status"] == "matched"
    assert result["customer"]["matched_customer"] == CUSTOMER
    assert result["line_items"][0]["status"] == "matched"
    assert result["line_items"][0]["matched_item"] == ITEM


def test_agent_requires_review_when_customer_catalog_missing(monkeypatch):
    patch_graph(
        monkeypatch,
        make_agent_result(include_customer_catalog=False),
    )

    result = product_matching_agent.invoke_product_matching_agent(
        PURCHASE_ORDER
    )

    assert result["customer"]["status"] == "review_required"
    assert result["customer"]["matched_customer"] is None


def test_agent_requires_review_when_item_catalog_missing(monkeypatch):
    patch_graph(
        monkeypatch,
        make_agent_result(include_item_catalog=False),
    )

    result = product_matching_agent.invoke_product_matching_agent(
        PURCHASE_ORDER
    )

    assert result["line_items"][0]["status"] == "review_required"
    assert result["line_items"][0]["matched_item"] is None


def test_agent_rejects_item_not_present_in_erpnext(monkeypatch):
    unknown_item = {
        "name": "OBT-UNKNOWN-999",
        "item_name": "Unknown Product",
    }

    patch_graph(
        monkeypatch,
        make_agent_result(item=unknown_item),
    )

    result = product_matching_agent.invoke_product_matching_agent(
        PURCHASE_ORDER
    )

    assert result["line_items"][0]["status"] == "review_required"
    assert result["line_items"][0]["matched_item"] is None


def test_agent_filters_unverified_candidates(monkeypatch):
    fake_result = make_agent_result()
    fake_result["result"]["line_items"][0]["candidates"].append(
        {"name": "FAKE-ITEM-001"}
    )

    patch_graph(monkeypatch, fake_result)

    result = product_matching_agent.invoke_product_matching_agent(
        PURCHASE_ORDER
    )

    assert result["line_items"][0]["candidates"] == [ITEM]


def test_agent_requires_review_for_unmatched_customer(monkeypatch):
    patch_graph(
        monkeypatch,
        make_agent_result(
            customer_status="unmatched",
            customer=None,
        ),
    )

    result = product_matching_agent.invoke_product_matching_agent(
        {
            **PURCHASE_ORDER,
            "customer_name": "Unknown Business",
        }
    )

    assert result["customer"]["status"] == "unmatched"
    assert result["customer"]["matched_customer"] is None


def test_agent_marks_missing_customer_as_not_provided(monkeypatch):
    patch_graph(monkeypatch, make_agent_result())

    result = product_matching_agent.invoke_product_matching_agent(
        {
            "customer_name": None,
            "line_items": PURCHASE_ORDER["line_items"],
        }
    )

    assert result["customer"]["status"] == "not_provided"
    assert result["customer"]["matched_customer"] is None


def test_agent_rejects_wrong_number_of_product_decisions(monkeypatch):
    fake_result = make_agent_result(line_items=[])

    patch_graph(monkeypatch, fake_result)

    try:
        product_matching_agent.invoke_product_matching_agent(
            PURCHASE_ORDER
        )
    except product_matching_agent.AgentMatchingError as exc:
        assert "invalid number" in str(exc)
    else:
        raise AssertionError("Expected AgentMatchingError.")