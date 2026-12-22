from fastapi import APIRouter
from backend.api.v1.endpoints import (
    auth,
    documents,
    erp,
    health,
    matching,
    orders,
    sales_orders,
    validation,
)


api_router = APIRouter()

api_router.include_router(
    health.router,
    tags=["Health"],
)

api_router.include_router(
    auth.router,
    prefix="/auth",
    tags=["Authentication"],
)

api_router.include_router(
    orders.router,
    prefix="/orders",
    tags=["Orders"],
)

api_router.include_router(
    documents.router,
    prefix="/orders",
    tags=["Order Documents"],
)

api_router.include_router(
    erp.router,
    prefix="/erp",
    tags=["ERPNext Integration"],
)

api_router.include_router(
    matching.router,
    prefix="/orders",
    tags=["Product Matching"],
)

api_router.include_router(
    validation.router,
    prefix="/orders",
    tags=["Validation"],
)

api_router.include_router(
    sales_orders.router,
    prefix="/orders",
    tags=["ERPNext Sales Orders"],
)
