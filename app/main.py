import asyncio

from fastapi import FastAPI, Depends
from fastapi.responses import PlainTextResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import initdb, async_sessionmaker
from app.core.db import get_session
from app.routers import product
from app.services.fetcher import ensure_seed, periodic_sync
from app.services.product import products_summary, list_products



app = FastAPI(
    title="Shop API",
    description="Async API service for shop data ingestion and querying",
)

app.include_router(product.router)


@app.on_event("startup")
async def startup_event() -> None:
    await initdb()
    # seed if empty
    async with async_sessionmaker() as session:
        seeded = await ensure_seed(session)
        if seeded:
            await session.commit()
    # background periodic sync
    asyncio.create_task(periodic_sync(async_sessionmaker))


@app.get("/info", response_class=PlainTextResponse)
async def info(session: AsyncSession = Depends(get_session)) -> str:
    summary = await products_summary(session)
    products = await list_products(session, limit=5, offset=0)
    first_image = next((p.main_image_url for p in products if p.main_image_url), "n/a")

    lines = [
        "=== DB Summary ===",
        f"Products total: {summary['products_total']}",
        f"Price range: {summary['price_min']} .. {summary['price_max']} (avg {summary['price_avg']})",
        f"Sample main image: {first_image}",
        "",
        "Categories:",
    ]
    if summary["categories"]:
        for c in summary["categories"]:
            lines.append(f"- {c['name']} (id={c['id']}): {c['product_count']} products")
    else:
        lines.append("- none")

    lines.append("")
    lines.append("Sample products (up to 5):")
    if products:
        for p in products:
            lines.append(
                f"- {p.name} (id={p.id}, external_id={p.external_id}) "
                f"price={p.price} main_image={p.main_image_url or 'n/a'}"
            )
    else:
        lines.append("- none")

    return "\n".join(lines)
