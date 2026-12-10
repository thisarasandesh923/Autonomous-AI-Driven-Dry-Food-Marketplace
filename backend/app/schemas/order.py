from datetime import datetime
from decimal import Decimal
from typing import Annotated, Generic, Literal, TypeVar

from pydantic import BaseModel, ConfigDict, StringConstraints, field_validator


FulfillmentStatus = Literal["PENDING", "CONFIRMED", "PROCESSING", "SHIPPED", "DELIVERED", "CANCELLED"]
OrderStatus = Literal[
    "PENDING", "CONFIRMED", "PROCESSING", "SHIPPED", "DELIVERED", "CANCELLED", "PARTIALLY_CANCELLED"
]
PaymentStatus = Literal["NOT_PAID", "TEST_CONFIRMED"]


class Delivery(BaseModel):
    model_config = ConfigDict(extra="forbid", from_attributes=True, str_strip_whitespace=True)

    recipient_name: Annotated[str, StringConstraints(min_length=1, max_length=150)]
    phone: Annotated[str, StringConstraints(min_length=1, max_length=30)]
    address_line_1: Annotated[str, StringConstraints(min_length=1, max_length=255)]
    address_line_2: Annotated[str, StringConstraints(max_length=255)] | None = None
    city: Annotated[str, StringConstraints(min_length=1, max_length=100)]
    postal_code: Annotated[str, StringConstraints(min_length=1, max_length=30)]
    country: Annotated[str, StringConstraints(min_length=1, max_length=100)]

    @field_validator("*")
    @classmethod
    def reject_null_bytes(cls, value: str | None) -> str | None:
        if value is not None and "\x00" in value:
            raise ValueError("Delivery fields cannot contain null bytes")
        return value

    @field_validator("address_line_2")
    @classmethod
    def normalize_optional_address(cls, value: str | None) -> str | None:
        return value or None


class OrderCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    delivery: Delivery
    payment_method: Literal["TEST_PAYMENT"]


class OrderItemRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    product_id: int
    product_name: str
    pack_size: str
    unit_price: Decimal
    quantity: int
    subtotal: Decimal


class FulfillmentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    order_id: int
    seller_id: int
    subtotal: Decimal
    status: FulfillmentStatus
    created_at: datetime
    updated_at: datetime
    cancelled_at: datetime | None
    items: list[OrderItemRead]


class SellerFulfillment(FulfillmentRead):
    currency: str


class SellerFulfillmentDetail(SellerFulfillment):
    delivery: Delivery


class BuyerOrderSummary(BaseModel):
    id: int
    status: OrderStatus
    payment_status: PaymentStatus
    total_price: Decimal
    currency: str
    created_at: datetime
    product_names: list[str]


class BuyerOrderDetail(BuyerOrderSummary):
    payment_method: Literal["TEST_PAYMENT"]
    delivery: Delivery
    fulfillments: list[FulfillmentRead]


T = TypeVar("T")


class Page(BaseModel, Generic[T]):
    items: list[T]
    total: int
    page: int
    page_size: int


class FulfillmentStatusUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: FulfillmentStatus
