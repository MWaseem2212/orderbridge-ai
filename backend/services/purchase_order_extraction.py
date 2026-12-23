from langchain_core.prompts import ChatPromptTemplate
from langchain_groq import ChatGroq
from backend.core.observability import observe_ai_operation
import re

from backend.core.config import settings
from backend.schemas.documents import PurchaseOrderExtraction



def _extract_explicit_customer_name(document_text: str) -> str | None:
    """Identify the buyer from the labelled customer section and PO title."""

    heading = re.search(
        r"(?im)^\s*(?:CUSTOMER(?:\s*/\s*SHIP\s*TO|\s+SHIP\s+TO)?|BUYER|BILL\s+TO)\s*(?:VENDOR|SUPPLIER|SELLER)?\s*:?[ \t]*$",
        document_text,
    )

    if heading is None:
        return None

    remainder = document_text[heading.end():]

    # Some PDF layouts merge the buyer and vendor column headings.
    # In those documents, use the PO title only when its company name
    # is also present in the customer section.
    title = re.search(
        r"(?im)^\s*(?P<name>[A-Z][A-Z0-9&.,'() -]{1,100}?)\s+PURCHASE\s+ORDER\s*$",
        document_text,
    )

    if title:
        title_name = title.group("name").strip()
        customer_section_preview = remainder[:600]

        if re.search(
            re.escape(title_name),
            customer_section_preview,
            flags=re.IGNORECASE,
        ):
            return title_name

    stop = re.search(
        r"(?im)^\s*(?:VENDOR|SUPPLIER|SELLER|ITEMS?|LINE\s+ITEMS?)\b",
        remainder,
    )
    section = remainder[:stop.start()] if stop else remainder

    labelled = re.search(
        r"(?im)^\s*(?:customer\s+name|buyer\s+name|company\s+name)\s*:\s*(.+?)\s*$",
        section,
    )
    if labelled:
        return labelled.group(1).strip() or None

    ignored = re.compile(
        r"(?i)^\s*(?:customer\s+type|contact\s+person|contact|email|phone|mobile|address|country|tax\s+id|ntn|strn)\s*:"
    )

    for line in section.splitlines():
        candidate = line.strip()

        if not candidate or ignored.search(candidate):
            continue

        if candidate.endswith(":"):
            continue

        if re.match(r"(?i)^(?:customer|buyer|bill\s+to)\s*$", candidate):
            continue

        return candidate

    return None


@observe_ai_operation(name="orderbridge-purchase-order-extraction", component="purchase_order_extraction")
def extract_purchase_order(
    document_text: str,
) -> PurchaseOrderExtraction:

    if not settings.groq_api_key:
        raise ValueError("Groq API key is not configured.")

    model = ChatGroq(
        model=settings.groq_model,
        api_key=settings.groq_api_key,
        temperature=0,
        timeout=30,
        max_retries=1,
    )

    structured_model = model.with_structured_output(
        PurchaseOrderExtraction,
        method="json_schema",
        strict=True,
    )

    prompt = ChatPromptTemplate.from_messages(
        [
            (
                "system",
                """
                You are a Purchase Order data extraction system.

                Extract information only from the supplied document.

                Rules:
                - Never invent missing information.
- Extract delivery_date only when explicitly stated in the document.
- Never assume delivery_date is the same as po_date.
- Return null when no delivery date is stated.
                - Use null for unavailable optional fields.
                - CUSTOMER / SHIP TO, BUYER, and BILL TO identify the customer.
                - VENDOR, SUPPLIER, and SELLER identify the supplier, never the customer.
                - Never use a vendor or supplier name as customer_name.
                - Never infer customer_name from the document issuer or vendor.
                - Preserve the original meaning of the document.
                - Extract every identifiable line item.
                - Do not calculate or guess missing prices.
                - Use a three-letter currency code when identifiable.
                - Add warnings for ambiguous or missing information.
                - Confidence must represent your estimated extraction
                  confidence, not verified correctness.
                """,
            ),
            (
                "human",
                "Extract Purchase Order information from:\n\n{text}",
            ),
        ]
    )

    extraction_chain = prompt | structured_model

    extracted = extraction_chain.invoke(
        {
            "text": document_text[:30000],
        }
    )

    # An explicitly labelled buyer section takes precedence over LLM inference.
    explicit_customer = _extract_explicit_customer_name(document_text)
    if explicit_customer:
        warnings = [
            warning for warning in extracted.warnings
            if not any(term in warning.lower() for term in ("customer name inferred", "ambiguous customer name", "vendor and customer names appear concatenated"))
        ]
        extracted = extracted.model_copy(
            update={
                "customer_name": explicit_customer,
                "warnings": warnings,
            }
        )

    return extracted