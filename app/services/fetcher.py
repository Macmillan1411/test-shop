import asyncio
from typing import Any, Dict, Iterable, List, Optional

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import Config
from app.core.logger import logger
from app.models.product import Product
from app.services.product import upsert_category, upsert_product_with_images_and_marks


def _extract_category(item: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """Extract category info from product payload."""
    cat = item.get("category") or {}
    category_id = cat.get("id") or item.get("category_id")
    name = cat.get("name") or item.get("category_name")
    if category_id is None and name is None:
        return None
    return {
        "external_id": category_id or 0,
        "name": name or "Unknown",
        "image_url": cat.get("image") or cat.get("image_url"),
        "parent_id": cat.get("parent_id"),
        "sort_order": cat.get("sort_order"),
    }


def _extract_images(item: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Extract images list from payload."""
    imgs = item.get("images") or item.get("photos") or []
    out: List[Dict[str, Any]] = []
    for img in imgs:
        url = (
            img.get("url")
            or img.get("image")
            or img.get("image_url")
            or img.get("Image_URL")
        )
        if not url:
            continue
        out.append(
            {
                "external_id": img.get("id") or img.get("Image_ID"),
                "url": url,
                "is_main": bool(img.get("is_main") or img.get("main") or img.get("MainImage")),
                "position": img.get("position"),
                "sort_order": img.get("sort_order"),
                "title": img.get("title"),
            }
        )
    return out


def _extract_marks(item: Dict[str, Any]) -> List[Dict[str, Any]]:
    marks = item.get("marks") or []
    out: List[Dict[str, Any]] = []
    for mark in marks:
        name = mark.get("Mark_Name") or mark.get("name")
        if not name:
            continue
        out.append(
            {
                "name": name,
                "color_code": mark.get("color_code"),
            }
        )
    return out


def _safe_price(val: Any) -> float:
    try:
        if val is None:
            return 0.0
        return float(val)
    except Exception:
        return 0.0


def _extract_product(item: Dict[str, Any], category_id: Optional[int], images: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    external_id = item.get("id") or item.get("external_id")
    if external_id is None:
        return None
    main_image_url = item.get("main_image") or item.get("image") or item.get("main_image_url")
    if not main_image_url and images:
        # prefer marked main, else first
        main_image_url = next((img["url"] for img in images if img.get("is_main")), images[0]["url"])
    return {
        "external_id": external_id,
        "name": item.get("name") or item.get("title") or "No name",
        "price": _safe_price(item.get("price") or item.get("cost") or item.get("min_price")),
        "old_price": _safe_price(item.get("old_price") or item.get("oldCost") or item.get("max_price")),
        "category_id": category_id,
        "main_image_url": main_image_url,
    }


async def fetch_json(client: httpx.AsyncClient, url: str) -> Any:
    resp = await client.get(url, timeout=15)
    resp.raise_for_status()
    return resp.json()


async def fetch_products_payloads() -> List[Dict[str, Any]]:
    """Fetch products from external endpoint (main page)."""
    urls = [Config.ON_MAIN_URL, Config.ON_MAIN_ALT_URL]
    res: Any = None
    async with httpx.AsyncClient() as client:
        last_err: Exception | None = None
        for url in urls:
            try:
                res = await fetch_json(client, url)
                logger.info("Fetcher succeeded: %s", url)
                break
            except httpx.HTTPStatusError as exc:
                last_err = exc
                body = exc.response.text[:500] if exc.response else ""
                logger.error(
                    "Fetcher HTTP error %s for %s: %s",
                    exc.response.status_code if exc.response else "?",
                    url,
                    body,
                )
            except Exception as exc:  # noqa: BLE001
                last_err = exc
                logger.error("Fetcher error for %s: %s", url, exc)
        if res is None:
            return {"products": [], "categories": []}

    products: List[Dict[str, Any]] = []
    categories: List[Dict[str, Any]] = []

    if isinstance(res, dict):
        # products containers
        for cand in (
            res.get("products"),
            res.get("items"),
            res.get("data"),
            res.get("results"),
            res.get("content"),
        ):
            if isinstance(cand, list):
                products.extend(cand)
                break
            if isinstance(cand, dict):
                inner_items = cand.get("items") or cand.get("results") or cand.get("data")
                if isinstance(inner_items, list):
                    products.extend(inner_items)
                    break

        # categories container (from provided payload shape)
        cats = res.get("categories")
        if isinstance(cats, list):
            categories.extend(cats)

    elif isinstance(res, list):
        products.extend(res)

    if not products:
        logger.warning("Fetcher received empty products")
    else:
        logger.info("Fetcher received %s products", len(products))

    if categories:
        logger.info("Fetcher received %s categories", len(categories))
    return {"products": products, "categories": categories}


async def sync_categories(session: AsyncSession, categories_payload: Iterable[Dict[str, Any]]) -> int:
    processed = 0
    for cat in categories_payload:
        mapped = {
            "external_id": cat.get("Category_ID") or cat.get("id"),
            "name": cat.get("Category_Name") or cat.get("name"),
            "image_url": cat.get("Category_Image") or cat.get("image_url"),
            "parent_id": cat.get("parent_category_id") or cat.get("parent_id"),
            "sort_order": cat.get("sort_order"),
        }
        if mapped["external_id"] is None or mapped["name"] is None:
            continue
        await upsert_category(session, mapped)
        processed += 1
    return processed


async def sync_products(session: AsyncSession, payloads: Iterable[Dict[str, Any]]) -> int:
    """Upsert products and related entities."""
    processed = 0
    for item in payloads:
        # product payloads here don't contain category info in provided sample, keep None
        images_data = _extract_images(item)
        marks_data = _extract_marks(item)
        product_data = _extract_product(item, None, images_data)
        if not product_data:
            logger.warning("Skipping product without id: %s", item)
            continue
        await upsert_product_with_images_and_marks(
            session, product_data, images_data, marks_data
        )
        processed += 1
    return processed


async def ensure_seed(session: AsyncSession) -> bool:
    """Seed DB if empty. Returns True if seeding performed."""
    count_stmt = select(Product).limit(1)
    result = await session.execute(count_stmt)
    exists = result.scalar_one_or_none() is not None
    if exists:
        return False

    data = await fetch_products_payloads()
    cat_count = await sync_categories(session, data["categories"])
    prod_count = await sync_products(session, data["products"])
    logger.info("Seeded database with %s products and %s categories", prod_count, cat_count)
    return True


async def periodic_sync(session_factory: async_sessionmaker[AsyncSession]) -> None:
    """Background loop to periodically sync products."""
    while True:
        try:
            async with session_factory() as session:
                data = await fetch_products_payloads()
                cat_count = await sync_categories(session, data["categories"])
                prod_count = await sync_products(session, data["products"])
                await session.commit()
                logger.info(
                    "Periodic sync complete: %s products, %s categories",
                    prod_count,
                    cat_count,
                )
        except Exception as exc:  # noqa: BLE001
            logger.exception("Periodic sync failed: %s", exc)
        await asyncio.sleep(Config.FETCH_INTERVAL_SECONDS)

