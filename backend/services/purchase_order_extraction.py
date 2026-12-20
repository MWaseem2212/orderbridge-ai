from langchain_core.prompts import ChatPromptTemplate
from langchain_groq import ChatGroq

from backend.core.config import settings
from backend.schemas.documents import PurchaseOrderExtraction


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
                - Use null for unavailable optional fields.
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

    return extraction_chain.invoke(
        {
            "text": document_text[:30000],
        }
    )