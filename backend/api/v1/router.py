from fastapi import APIRouter
from backend.api.v1.endpoints import (
    auth,
    documents,
    health,
    orders,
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
