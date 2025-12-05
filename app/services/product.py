from typing import Iterable, List, Optional, Sequence

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from sqlmodel import select as sql_select

from app.models.product import Category, Product, ProductImage, ProductMark


async def upsert_category(session: AsyncSession, data: dict) -> Category:
    """Insert or update a category by external_id."""
    stmt = sql_select(Category).where(Category.external_id == data["external_id"])
    result = await session.execute(stmt)
    category = result.scalar_one_or_none()
    if category:
        for field in ("name", "image_url", "parent_id", "sort_order"):
            if field in data and data[field] is not None:
                setattr(category, field, data[field])
    else:
        category = Category(**data)
        session.add(category)
    return category


async def upsert_product_with_images_and_marks(
    session: AsyncSession,
    product_data: dict,
    images_data: Iterable[dict],
    marks_data: Iterable[dict],
) -> Product:
    """Insert/update product by external_id and replace its images."""
    stmt = sql_select(Product).where(Product.external_id == product_data["external_id"])
    result = await session.execute(stmt)
    product = result.scalar_one_or_none()
    if product:
        for field in ("name", "price", "old_price", "category_id", "main_image_url"):
            if field in product_data and product_data[field] is not None:
                setattr(product, field, product_data[field])
    else:
        product = Product(**product_data)
        session.add(product)

    # ensure product has an id before using it in FK
    await session.flush()

    # replace images atomically
    await session.execute(delete(ProductImage).where(ProductImage.product_id == product.id))
    for img in images_data:
        session.add(ProductImage(product_id=product.id, **img))

    # replace marks atomically
    await session.execute(delete(ProductMark).where(ProductMark.product_id == product.id))
    for mark in marks_data:
        session.add(ProductMark(product_id=product.id, **mark))

    return product


async def list_products(
    session: AsyncSession,
    *,
    q: Optional[str] = None,
    min_price: Optional[float] = None,
    max_price: Optional[float] = None,
    category_id: Optional[int] = None,
    limit: int = 20,
    offset: int = 0,
) -> Sequence[Product]:
    """Filterable list of products."""
    stmt = (
        sql_select(Product)
        .options(
            selectinload(Product.images),
            selectinload(Product.category),
        )
        .offset(offset)
        .limit(limit)
    )
    if q:
        stmt = stmt.where(Product.name.ilike(f"%{q}%"))
    if min_price is not None:
        stmt = stmt.where(Product.price >= min_price)
    if max_price is not None:
        stmt = stmt.where(Product.price <= max_price)
    if category_id:
        stmt = stmt.where(Product.category_id == category_id)
    result = await session.execute(stmt)
    return result.scalars().all()


async def products_summary(session: AsyncSession) -> dict:
    """Aggregate summary for /info endpoint."""
    (total,) = (await session.execute(select(func.count(Product.id)))).one()
    (pmin,) = (await session.execute(select(func.min(Product.price)))).one()
    (pmax,) = (await session.execute(select(func.max(Product.price)))).one()
    (pavg,) = (await session.execute(select(func.avg(Product.price)))).one()

    category_counts = await session.execute(
        select(Category.id, Category.name, func.count(Product.id))
        .outerjoin(Product, Product.category_id == Category.id)
        .group_by(Category.id, Category.name)
    )
    categories = [
        {"id": cid, "name": name, "product_count": cnt}
        for cid, name, cnt in category_counts.all()
    ]

    return {
        "products_total": total or 0,
        "price_min": pmin,
        "price_max": pmax,
        "price_avg": pavg,
        "categories": categories,
    }
