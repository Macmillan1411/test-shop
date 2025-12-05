from typing import List, Optional

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_session
from app.schemas.product import (
    ProductRead,
)
from app.services.product import list_products

router = APIRouter(prefix="/products", tags=["products"])


@router.get("/", response_model=List[ProductRead])
async def get_products(
    q: Optional[str] = None,
    min_price: Optional[float] = None,
    max_price: Optional[float] = None,
    category_id: Optional[int] = None,
    limit: int = 20,
    offset: int = 0,
    session: AsyncSession = Depends(get_session),
):
    products = await list_products(
        session,
        q=q,
        min_price=min_price,
        max_price=max_price,
        category_id=category_id,
        limit=limit,
        offset=offset,
    )
    return products


