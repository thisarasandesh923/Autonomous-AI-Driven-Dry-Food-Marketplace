from datetime import datetime
from decimal import Decimal

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Numeric, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.order_item import OrderItem
from app.models.user import Base


class OrderFulfillment(Base):
    __tablename__ = "order_fulfillments"
    __table_args__ = (
        UniqueConstraint("order_id", "seller_id", name="uq_order_fulfillments_order_seller"),
        CheckConstraint("subtotal >= 0", name="ck_order_fulfillments_subtotal_nonnegative"),
        CheckConstraint(
            "status IN ('PENDING', 'CONFIRMED', 'PROCESSING', 'SHIPPED', 'DELIVERED', 'CANCELLED')",
            name="ck_order_fulfillments_status",
        ),
        CheckConstraint("(status = 'CANCELLED') = (cancelled_at IS NOT NULL)", name="ck_order_fulfillments_cancelled_at"),
        Index("ix_order_fulfillments_seller_created", "seller_id", "created_at", "id"),
        Index("ix_order_fulfillments_seller_status", "seller_id", "status"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id"))
    seller_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    subtotal: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    status: Mapped[str] = mapped_column(String(30), server_default="PENDING")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    items: Mapped[list[OrderItem]] = relationship(order_by=OrderItem.id)
