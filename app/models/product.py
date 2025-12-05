from datetime import datetime, timezone
from typing import Optional, List

from sqlalchemy import Column, DateTime, func
from sqlmodel import Field, Relationship, SQLModel


class Category(SQLModel, table=True):
    __tablename__ = "categories"

    id: Optional[int] = Field(default=None, primary_key=True)
    external_id: int = Field(index=True, unique=True)
    name: str = Field(index=True)
    image_url: Optional[str] = None
    parent_id: Optional[int] = Field(default=None, foreign_key="categories.id", index=True)
    sort_order: Optional[int] = Field(default=None, index=True)

    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        sa_column=Column(DateTime(timezone=True), server_default=func.now()),
    )
    updated_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        sa_column=Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now()),
    )

    products: List["Product"] = Relationship(back_populates="category")


class Product(SQLModel, table=True):
    __tablename__ = "products"

    id: Optional[int] = Field(default=None, primary_key=True)
    external_id: int = Field(index=True, unique=True)
    name: str = Field(index=True)
    price: float = Field(index=True)
    old_price: Optional[float] = None
    category_id: Optional[int] = Field(default=None, foreign_key="categories.id", index=True)
    main_image_url: Optional[str] = None

    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        sa_column=Column(DateTime(timezone=True), server_default=func.now()),
    )
    updated_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        sa_column=Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now()),
    )

    category: Optional[Category] = Relationship(back_populates="products")
    images: List["ProductImage"] = Relationship(
        back_populates="product", sa_relationship_kwargs={"cascade": "all, delete-orphan"}
    )


class ProductImage(SQLModel, table=True):
    __tablename__ = "product_images"

    id: Optional[int] = Field(default=None, primary_key=True)
    product_id: int = Field(foreign_key="products.id", index=True)
    external_id: Optional[int] = Field(default=None, index=True)
    url: str
    is_main: bool = Field(default=False, index=True)
    position: Optional[str] = None
    sort_order: Optional[int] = None
    title: Optional[str] = None

    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        sa_column=Column(DateTime(timezone=True), server_default=func.now()),
    )

    product: Optional[Product] = Relationship(back_populates="images")
