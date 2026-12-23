import json
import logging
from urllib.parse import quote

import httpx

from backend.core.config import settings


logger = logging.getLogger(__name__)


class ERPNextConfigurationError(Exception):
    pass


class ERPNextAPIError(Exception):
    def __init__(
        self,
        message: str,
        status_code: int | None = None,
    ):
        self.status_code = status_code
        super().__init__(message)


class ERPNextClient:

    def __init__(
        self,
        transport: httpx.BaseTransport | None = None,
    ) -> None:

        if not all(
            (
                settings.erpnext_base_url,
                settings.erpnext_api_key,
                settings.erpnext_api_secret,
            )
        ):
            raise ERPNextConfigurationError(
                "ERPNext API configuration is incomplete."
            )

        self.client = httpx.Client(
            base_url=(
                f"{settings.erpnext_base_url.rstrip('/')}/api/v2/"
            ),
            headers={
                "Authorization": (
                    f"token {settings.erpnext_api_key}:"
                    f"{settings.erpnext_api_secret}"
                ),
                "Accept": "application/json",
                "Content-Type": "application/json",
            },
            timeout=settings.erpnext_timeout_seconds,
            transport=transport,
        )

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        self.close()

    def close(self) -> None:
        self.client.close()

    def list_documents(
        self,
        doctype: str,
        fields: list[str],
        page_size: int = 100,
    ) -> list[dict]:

        documents = []
        start = 0

        while True:
            try:
                response = self.client.get(
                    f"document/{quote(doctype, safe='')}",
                    params={
                        "fields": json.dumps(fields),
                        "start": start,
                        "limit": page_size,
                    },
                )

                response.raise_for_status()
                payload = response.json()

            except httpx.HTTPStatusError as exc:
                logger.error(
                    "ERPNext returned HTTP status %s for DocType %s",
                    exc.response.status_code,
                    doctype,
                )

                raise ERPNextAPIError(
                    "ERPNext rejected the data request.",
                    exc.response.status_code,
                ) from exc

            except httpx.HTTPError as exc:
                logger.exception(
                    "ERPNext network request failed for %s",
                    doctype,
                )

                raise ERPNextAPIError(
                    "Could not communicate with ERPNext."
                ) from exc

            except ValueError as exc:
                raise ERPNextAPIError(
                    "ERPNext returned an invalid JSON response."
                ) from exc

            if not isinstance(payload, dict):
                raise ERPNextAPIError(
                    "ERPNext returned an unexpected response."
                )

            page = payload.get("data")

            if not isinstance(page, list):
                raise ERPNextAPIError(
                    "ERPNext returned an unexpected data format."
                )

            documents.extend(page)

            if not payload.get("has_next_page", False):
                break

            if not page:
                break

            start += len(page)

        return documents

    def create_document(
        self,
        doctype: str,
        document_data: dict,
    ) -> dict:
        try:
            response = self.client.post(
                f"document/{quote(doctype, safe='')}",
                json=document_data,
            )

            response.raise_for_status()
            payload = response.json()

        except httpx.HTTPStatusError as exc:
            response_detail = (
                exc.response.text.strip()[:2000]
                or "<empty response body>"
            )

            logger.error(
                "ERPNext rejected creation of DocType %s with status %s. "
                "Response body: %s",
                doctype,
                exc.response.status_code,
                response_detail,
            )

            raise ERPNextAPIError(
                (
                    "ERPNext rejected the document creation request. "
                    f"ERPNext response: {response_detail}"
                ),
                exc.response.status_code,
            ) from exc

        except httpx.HTTPError as exc:
            logger.exception(
                "ERPNext document creation request failed for %s",
                doctype,
            )

            raise ERPNextAPIError(
                "ERPNext document creation outcome could not be confirmed."
            ) from exc

        except ValueError as exc:
            raise ERPNextAPIError(
                "ERPNext returned an invalid creation response."
            ) from exc

        if not isinstance(payload, dict):
            raise ERPNextAPIError(
                "ERPNext returned an unexpected creation response."
            )

        document = payload.get("data")

        if not isinstance(document, dict):
            raise ERPNextAPIError(
                "ERPNext did not return the created document."
            )

        return document
