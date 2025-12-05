from typing import List, Optional

from pydantic import BaseModel, Field, HttpUrl


class CategoryBase(BaseModel):
    external_id: int
    name: str
    image_url: Optional[HttpUrl] = None
    parent_id: Optional[int] = None
    sort_order: Optional[int] = None


class CategoryRead(CategoryBase):
    id: int


class ProductImageBase(BaseModel):
    external_id: Optional[int] = None
    url: HttpUrl
    is_main: bool = False
    position: Optional[str] = None
    sort_order: Optional[int] = None
    title: Optional[str] = None


class ProductImageCreate(ProductImageBase):
    pass


class ProductImageRead(ProductImageBase):
    id: int


class ProductBase(BaseModel):
    external_id: int
    name: str
    price: float = Field(ge=0)
    old_price: Optional[float] = Field(default=None, ge=0)
    category_id: Optional[int] = None
    main_image_url: Optional[HttpUrl] = None


class ProductCreate(ProductBase):
    images: List[ProductImageCreate] = []


class ProductUpdate(BaseModel):
    name: Optional[str] = None
    price: Optional[float] = Field(default=None, ge=0)
    old_price: Optional[float] = Field(default=None, ge=0)
    category_id: Optional[int] = None
    main_image_url: Optional[HttpUrl] = None
    images: Optional[List[ProductImageCreate]] = None  # replace images if provided


class ProductRead(ProductBase):
    id: int
    category: Optional[CategoryRead] = None
    images: List[ProductImageRead] = []
