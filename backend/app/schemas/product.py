from decimal import Decimal
from typing import Annotated

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    HttpUrl,
    RootModel,
    StrictBool,
    StringConstraints,
    model_validator,
    with_config,
)
from typing_extensions import TypedDict


ProductName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255)]
ShortText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
Description = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
ProductPrice = Annotated[Decimal, Field(gt=0, max_digits=12, decimal_places=2)]
ProductImage = Annotated[HttpUrl | None, Field(max_length=2048)]
ShelfLife = Annotated[str | None, Field(max_length=100)]


class ProductCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: ProductName
    description: Description
    category: ShortText
    price: ProductPrice
    pack_size: ShortText
    stock_quantity: int = Field(ge=0, le=2_147_483_647)
    image_url: ProductImage = None
    origin: ShortText
    ingredients: str | None = None
    allergens: str | None = None
    packaging: str | None = None
    shelf_life: ShelfLife = None
    storage_instructions: str | None = None


class ProductRead(ProductCreate):
    model_config = ConfigDict(from_attributes=True)

    id: int
    seller_id: int
    is_active: bool


@with_config(ConfigDict(extra="forbid"))
class ProductEditableFields(TypedDict, total=False):
    name: ProductName
    description: Description
    category: ShortText
    price: ProductPrice
    pack_size: ShortText
    image_url: ProductImage
    origin: ShortText
    ingredients: str | None
    allergens: str | None
    packaging: str | None
    shelf_life: ShelfLife
    storage_instructions: str | None


class ProductUpdate(RootModel[ProductEditableFields]):
    model_config = ConfigDict(json_schema_extra={"minProperties": 1})

    @model_validator(mode="after")
    def require_changes(self) -> "ProductUpdate":
        if not self.root:
            raise ValueError("Provide at least one editable product field")
        return self


class ProductAvailabilityUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    is_active: StrictBool


class SellerSummary(BaseModel):
    id: int
    name: str


class ProductDetail(ProductRead):
    seller: SellerSummary


class ProductPage(BaseModel):
    items: list[ProductRead]
    total: int
    page: int
    page_size: int
