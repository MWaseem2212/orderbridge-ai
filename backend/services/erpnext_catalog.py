from backend.services.erpnext_client import ERPNextClient


def get_customers(client: ERPNextClient) -> list[dict]:

    return client.list_documents(
        "Customer",
        fields=[
            "name",
            "customer_name",
            "customer_type",
            "customer_group",
            "territory",
            "disabled",
        ],
    )


def get_items(client: ERPNextClient) -> list[dict]:

    return client.list_documents(
        "Item",
        fields=[
            "name",
            "item_name",
            "description",
            "item_group",
            "stock_uom",
            "disabled",
            "is_sales_item",
        ],
    )


def get_price_lists(client: ERPNextClient) -> list[dict]:

    return client.list_documents(
        "Price List",
        fields=[
            "name",
            "currency",
            "selling",
            "buying",
            "enabled",
        ],
    )


def get_item_prices(client: ERPNextClient) -> list[dict]:

    return client.list_documents(
        "Item Price",
        fields=[
            "name",
            "item_code",
            "price_list",
            "price_list_rate",
            "currency",
            "uom",
            "valid_from",
            "valid_upto",
            "customer",
            "selling",
            "buying",
        ],
    )


def get_stock_bins(client: ERPNextClient) -> list[dict]:

    return client.list_documents(
        "Bin",
        fields=[
            "item_code",
            "warehouse",
            "actual_qty",
            "reserved_qty",
            "projected_qty",
        ],
    )