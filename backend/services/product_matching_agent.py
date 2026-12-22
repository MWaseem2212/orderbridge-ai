import json
from typing import Annotated, Literal, TypedDict

from langchain_core.messages import AnyMessage, SystemMessage, ToolMessage
from langchain_core.tools import tool
from langchain_groq import ChatGroq
from langgraph.graph import END, StateGraph
from langgraph.graph.message import add_messages
from langgraph.prebuilt import ToolNode
from pydantic import BaseModel, Field

from backend.core.config import settings
from backend.services.erpnext_catalog import get_customers, get_items
from backend.services.erpnext_client import (
    ERPNextAPIError,
    ERPNextClient,
    ERPNextConfigurationError,
)


class AgentMatchingError(Exception):
    """Raised when the matching agent cannot produce a valid result."""


class MatchingState(TypedDict):
    messages: Annotated[list[AnyMessage], add_messages]
    result: dict


class CustomerDecision(BaseModel):
    status: Literal[
        "matched",
        "review_required",
        "unmatched",
        "not_provided",
    ]
    confidence: float = Field(ge=0, le=1)
    matched_customer: dict | None
    candidates: list[dict]
    reasoning: str


class ProductDecision(BaseModel):
    status: Literal["matched", "review_required", "unmatched"]
    confidence: float = Field(ge=0, le=1)
    match_method: str
    matched_item: dict | None
    candidates: list[dict]
    reasoning: str


class AgentMatchingResult(BaseModel):
    customer: CustomerDecision
    line_items: list[ProductDecision]


@tool
def get_erpnext_customers() -> str:
    """Retrieve active ERPNext customers for purchase-order matching."""
    with ERPNextClient() as client:
        customers = get_customers(client)

    return json.dumps(
        [item for item in customers if not item.get("disabled")],
        default=str,
    )


@tool
def get_erpnext_sales_items() -> str:
    """Retrieve active ERPNext sales items for product matching."""
    with ERPNextClient() as client:
        items = get_items(client)

    return json.dumps(
        [
            item
            for item in items
            if not item.get("disabled") and item.get("is_sales_item")
        ],
        default=str,
    )


AGENT_PROMPT = """
You are the OrderBridge AI ERPNext matching agent.

The user message contains extracted purchase-order data.
You must match its customer and every product line against
actual ERPNext records.

REQUIRED TOOL USAGE:
- Call get_erpnext_customers.
- Call get_erpnext_sales_items.
- Examine the returned records before making decisions.

CUSTOMER MATCHING:
Compare the PO customer name with ERPNext customer names
and identifiers. Consider clear name variations, but never
invent or assume customer records.

PRODUCT MATCHING:
Compare each PO product description with ERPNext item code,
item name, description, item group and stock UOM where available.
Consider the complete product meaning and attributes.

DECISIONS:
- matched: exactly one ERPNext record is clearly supported.
- review_required: uncertainty or multiple plausible records.
- unmatched: no suitable ERPNext record.
- not_provided: customer name was not provided.

Return exactly one product decision per input line, in original
order. Never omit, reorder or add product lines.

For selected records, include the exact ERPNext record.
Candidates must also be actual records returned by the tools.

Confidence is an estimate, not a calibrated probability.
Explain supporting evidence and uncertainty.

Do not calculate prices, check stock, approve orders,
create Sales Orders or modify ERPNext records.
"""


def build_matching_graph():
    if not settings.groq_api_key:
        raise AgentMatchingError("Groq API configuration is missing.")

    model = ChatGroq(
        api_key=settings.groq_api_key,
        model=settings.groq_model,
        temperature=0,
        max_retries=2,
    )

    tools = [get_erpnext_customers, get_erpnext_sales_items]
    model_with_tools = model.bind_tools(tools)

    def agent_node(state: MatchingState):
        response = model_with_tools.invoke(
            [
                SystemMessage(content=AGENT_PROMPT),
                *state["messages"],
            ]
        )
        return {"messages": [response]}

    def route_after_agent(state: MatchingState):
        if getattr(state["messages"][-1], "tool_calls", None):
            return "tools"
        return "finalize"

    def finalize_node(state: MatchingState):
        schema = json.dumps(
            AgentMatchingResult.model_json_schema(),
            ensure_ascii=False,
        )

        structured_model = model.with_structured_output(
            AgentMatchingResult,
            method="json_mode",
        )

        result = structured_model.invoke(
            [
                SystemMessage(
                    content=(
                        AGENT_PROMPT
                        + "\nFINAL OUTPUT REQUIREMENTS:"
                        + "\nReturn only a valid JSON object."
                        + "\nFollow this Pydantic JSON schema:"
                        + "\n"
                        + schema
                        + "\nReturn one decision for every input line."
                        + "\nUse only records returned by ERPNext tools."
                        + "\nNever invent ERPNext records."
                    )
                ),
                *state["messages"],
            ]
        )

        return {"result": result.model_dump()}

    builder = StateGraph(MatchingState)
    builder.add_node("agent", agent_node)
    builder.add_node("tools", ToolNode(tools))
    builder.add_node("finalize", finalize_node)

    builder.set_entry_point("agent")
    builder.add_conditional_edges(
        "agent",
        route_after_agent,
        {"tools": "tools", "finalize": "finalize"},
    )
    builder.add_edge("tools", "agent")
    builder.add_edge("finalize", END)

    return builder.compile()


def _verified_candidates(
    candidates: list[dict],
    catalog: dict[str, dict],
) -> list[dict]:
    verified = []
    seen = set()

    for candidate in candidates:
        if not isinstance(candidate, dict):
            continue

        name = candidate.get("name")
        if name in catalog and name not in seen:
            verified.append(catalog[name])
            seen.add(name)

    return verified


def invoke_product_matching_agent(
    extracted_purchase_order: dict,
) -> dict:
    expected_lines = extracted_purchase_order.get("line_items") or []

    try:
        graph = build_matching_graph()
        result = graph.invoke(
            {
                "messages": [
                    {
                        "role": "user",
                        "content": json.dumps(
                            extracted_purchase_order,
                            default=str,
                        ),
                    }
                ],
                "result": {},
            },
            config={"recursion_limit": 8},
        )
    except (ERPNextConfigurationError, ERPNextAPIError):
        raise
    except AgentMatchingError:
        raise
    except Exception as exc:
        raise AgentMatchingError(
            "Matching agent execution failed."
        ) from exc

    matching_result = result.get("result")

    if not isinstance(matching_result, dict):
        raise AgentMatchingError(
            "Matching agent returned an invalid result."
        )

    customer_records = None
    item_records = None

    for message in result.get("messages", []):
        if not isinstance(message, ToolMessage):
            continue

        try:
            records = json.loads(message.content)
        except (TypeError, ValueError):
            continue

        if not isinstance(records, list):
            continue

        if message.name == "get_erpnext_customers":
            customer_records = records
        elif message.name == "get_erpnext_sales_items":
            item_records = records

    customer_result = matching_result.get("customer")
    line_results = matching_result.get("line_items")

    if not isinstance(customer_result, dict):
        raise AgentMatchingError("Agent customer decision is invalid.")

    if (
        not isinstance(line_results, list)
        or len(line_results) != len(expected_lines)
    ):
        raise AgentMatchingError(
            "Agent returned an invalid number of product decisions."
        )

    if any(not isinstance(line, dict) for line in line_results):
        raise AgentMatchingError("Agent product decision is invalid.")

    customer_catalog = {
        record["name"]: record
        for record in (customer_records or [])
        if isinstance(record, dict) and record.get("name")
    }

    item_catalog = {
        record["name"]: record
        for record in (item_records or [])
        if isinstance(record, dict) and record.get("name")
    }

    customer_name = extracted_purchase_order.get("customer_name")

    if not customer_name or not str(customer_name).strip():
        customer_result.update(
            status="not_provided",
            confidence=1.0,
            matched_customer=None,
            candidates=[],
            reasoning="Customer name was not provided in the PO.",
        )
    elif customer_records is None:
        customer_result.update(
            status="review_required",
            matched_customer=None,
            candidates=[],
            reasoning="ERPNext customer catalog was not retrieved.",
        )
    else:
        selected = customer_result.get("matched_customer")
        selected_name = selected.get("name") if isinstance(selected, dict) else None

        if customer_result.get("status") == "matched":
            if selected_name not in customer_catalog:
                customer_result.update(
                    status="review_required",
                    matched_customer=None,
                    reasoning="Selected customer was not verified in ERPNext.",
                )
            else:
                customer_result["matched_customer"] = customer_catalog[
                    selected_name
                ]

        customer_result["candidates"] = _verified_candidates(
            customer_result.get("candidates", []),
            customer_catalog,
        )

    for line in line_results:
        if item_records is None:
            line.update(
                status="review_required",
                matched_item=None,
                candidates=[],
                reasoning="ERPNext item catalog was not retrieved.",
            )
            continue

        selected = line.get("matched_item")
        selected_name = selected.get("name") if isinstance(selected, dict) else None

        if line.get("status") == "matched":
            if selected_name not in item_catalog:
                line.update(
                    status="review_required",
                    matched_item=None,
                    reasoning="Selected item was not verified in ERPNext.",
                )
            else:
                line["matched_item"] = item_catalog[selected_name]

        line["candidates"] = _verified_candidates(
            line.get("candidates", []),
            item_catalog,
        )

    return matching_result