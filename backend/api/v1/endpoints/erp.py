from fastapi import APIRouter, Depends, HTTPException, Query

from backend.api.dependencies import get_current_user
from backend.core.config import settings
from backend.models.user import User
from backend.services.erpnext_client import (
    ERPNextAPIError,
    ERPNextClient,
    ERPNextConfigurationError,
)
from backend.services.erpnext_catalog import (
    get_customers,
    get_items,
    get_item_prices,
    get_price_lists,
    get_stock_bins,
)


router = APIRouter()


def execute_erp_request(operation):

    try:
        with ERPNextClient() as client:
            return operation(client)

    except ERPNextConfigurationError as exc:
        raise HTTPException(
            status_code=503,
            detail=str(exc),
        ) from exc

    except ERPNextAPIError as exc:
        raise HTTPException(
            status_code=502,
            detail=str(exc),
        ) from exc


@router.get("/customers")
def retrieve_customers(
    search: str | None = Query(default=None, max_length=150),
    current_user: User = Depends(get_current_user),
):

    customers = execute_erp_request(get_customers)

    if search:
        search_term = search.casefold()

        customers = [
            customer
            for customer in customers
            if search_term in (
                customer.get("customer_name") or ""
            ).casefold()
            or search_term in (
                customer.get("name") or ""
            ).casefold()
        ]

    return customers


@router.get("/items")
def retrieve_items(
    search: str | None = Query(default=None, max_length=150),
    current_user: User = Depends(get_current_user),
):

    items = execute_erp_request(get_items)

    items = [
        item for item in items
        if not item.get("disabled")
        and item.get("is_sales_item")
    ]

    if search:
        search_term = search.casefold()

        items = [
            item for item in items
            if search_term in (
                item.get("name") or ""
            ).casefold()
            or search_term in (
                item.get("item_name") or ""
            ).casefold()
            or search_term in (
                item.get("description") or ""
            ).casefold()
        ]

    return items


@router.get("/price-lists")
def retrieve_price_lists(
    current_user: User = Depends(get_current_user),
):

    return execute_erp_request(get_price_lists)


@router.get("/prices")
def retrieve_item_prices(
    price_list: str | None = None,
    current_user: User = Depends(get_current_user),
):

    prices = execute_erp_request(get_item_prices)

    selected_price_list = (
        price_list or settings.erpnext_price_list
    )

    return [
        price
        for price in prices
        if price.get("price_list") == selected_price_list
        and price.get("selling")
    ]


@router.get("/stock")
def retrieve_stock(
    item_code: str | None = None,
    warehouse: str | None = None,
    current_user: User = Depends(get_current_user),
):

    stock = execute_erp_request(get_stock_bins)

    selected_warehouse = (
        warehouse or settings.erpnext_warehouse
    )

    if item_code:
        stock = [
            item for item in stock
            if item.get("item_code") == item_code
        ]

    if selected_warehouse:
        stock = [
            item for item in stock
            if item.get("warehouse") == selected_warehouse
        ]

    return stock