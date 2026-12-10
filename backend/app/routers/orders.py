import hashlib
import json
from collections.abc import Collection
from datetime import datetime, timezone
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, Path, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.core.dependencies import require_role
from app.db.database import engine
from app.db.locks import lock_buyer
from app.models.cart_item import CartItem
from app.models.order import Order
from app.models.order_fulfillment import OrderFulfillment
from app.models.order_item import OrderItem
from app.models.product import Product
from app.schemas.order import (
    BuyerOrderDetail,
    BuyerOrderSummary,
    Delivery,
    FulfillmentRead,
    FulfillmentStatus,
    FulfillmentStatusUpdate,
    OrderCreate,
    OrderStatus,
    Page,
    SellerFulfillment,
    SellerFulfillmentDetail,
)

router = APIRouter(tags=["Orders"])

Buyer = Annotated[dict, Depends(require_role("buyer"))]
Seller = Annotated[dict, Depends(require_role("seller"))]
MAX_INTEGER = 2_147_483_647
MAX_TOTAL = Decimal("999999999999.99")
ResourceId = Annotated[int, Path(ge=1, le=MAX_INTEGER)]
PageNumber = Annotated[int, Query(ge=1, le=MAX_INTEGER)]
PageSize = Annotated[int, Query(ge=1, le=100)]
IdempotencyKey = Annotated[str, Header(min_length=1, max_length=128, pattern=r"^[!-~]+$")]

ORDER_GRAPH = selectinload(Order.fulfillments).selectinload(OrderFulfillment.items)
TRANSITIONS = {
    "PENDING": {"CONFIRMED", "CANCELLED"},
    "CONFIRMED": {"PROCESSING", "CANCELLED"},
    "PROCESSING": {"SHIPPED"},
    "SHIPPED": {"DELIVERED"},
}


def order_status(fulfillments: Collection[OrderFulfillment]) -> OrderStatus:
    statuses = {fulfillment.status for fulfillment in fulfillments}
    if statuses == {"CANCELLED"}:
        return "CANCELLED"
    if statuses == {"DELIVERED"}:
        return "DELIVERED"
    if statuses == {"DELIVERED", "CANCELLED"}:
        return "PARTIALLY_CANCELLED"
    if statuses == {"PENDING"}:
        return "PENDING"
    if statuses == {"CONFIRMED"}:
        return "CONFIRMED"
    if statuses <= {"SHIPPED", "DELIVERED", "CANCELLED"}:
        return "SHIPPED"
    return "PROCESSING"


def buyer_summary(order: Order) -> BuyerOrderSummary:
    return BuyerOrderSummary(
        id=order.id,
        status=order_status(order.fulfillments),
        payment_status=order.payment_status,
        total_price=order.total_price,
        currency=order.currency,
        created_at=order.created_at,
        product_names=list(dict.fromkeys(
            item.product_name for fulfillment in order.fulfillments for item in fulfillment.items
        )),
    )


def buyer_detail(order: Order) -> BuyerOrderDetail:
    return BuyerOrderDetail(
        **buyer_summary(order).model_dump(),
        payment_method=order.payment_method,
        delivery=Delivery.model_validate(order),
        fulfillments=[FulfillmentRead.model_validate(fulfillment) for fulfillment in order.fulfillments],
    )


def lock_products(session: Session, product_ids: Collection[int]) -> dict[int, Product]:
    # NO KEY UPDATE serializes inventory writers while permitting FK checks.
    products = session.scalars(
        select(Product).where(Product.id.in_(product_ids)).order_by(Product.id).with_for_update(key_share=True)
    )
    return {product.id: product for product in products}


def checkout_cart(session: Session, buyer_id: int) -> tuple[list[CartItem], list[OrderFulfillment]]:
    cart_query = select(CartItem).where(CartItem.buyer_id == buyer_id)
    product_ids = session.scalars(cart_query.with_only_columns(CartItem.product_id)).all()
    if not product_ids:
        raise HTTPException(status_code=409, detail="Shopping cart is empty")

    products = lock_products(session, product_ids)
    cart = session.scalars(cart_query.order_by(CartItem.product_id).with_for_update()).all()
    if not cart or {entry.product_id for entry in cart} != set(products):
        raise HTTPException(status_code=409, detail="The cart or its products changed during checkout")
    by_seller: dict[int, OrderFulfillment] = {}
    for entry in cart:
        product = products[entry.product_id]
        if not product.is_active:
            raise HTTPException(status_code=409, detail="A cart product is unavailable")
        if entry.quantity > product.stock_quantity:
            raise HTTPException(status_code=409, detail=f"Insufficient stock for {product.name}")

        fulfillment = by_seller.get(product.seller_id)
        if fulfillment is None:
            fulfillment = OrderFulfillment(seller_id=product.seller_id, subtotal=Decimal("0.00"))
            by_seller[product.seller_id] = fulfillment
        subtotal = product.price * entry.quantity
        fulfillment.subtotal += subtotal
        fulfillment.items.append(OrderItem(
            product_id=product.id,
            product_name=product.name,
            pack_size=product.pack_size,
            unit_price=product.price,
            quantity=entry.quantity,
            subtotal=subtotal,
        ))
        product.stock_quantity -= entry.quantity

    return list(cart), list(by_seller.values())


@router.post("/buyer/orders", response_model=BuyerOrderDetail, status_code=201)
def create_order(data: OrderCreate, idempotency_key: IdempotencyKey, buyer: Buyer):
    normalized = json.dumps(data.model_dump(mode="json"), sort_keys=True, separators=(",", ":"))
    request_hash = hashlib.sha256(normalized.encode("utf-8")).hexdigest()
    buyer_id = buyer["id"]
    with Session(engine) as session, session.begin():
        lock_buyer(session, buyer_id)
        order = session.scalar(
            select(Order)
            .where(Order.buyer_id == buyer_id, Order.idempotency_key == idempotency_key)
            .options(ORDER_GRAPH)
        )
        if order is not None:
            if order.request_hash != request_hash:
                raise HTTPException(status_code=409, detail="Idempotency key was already used for a different request")
            return buyer_detail(order)

        cart, fulfillments = checkout_cart(session, buyer_id)
        total = sum(fulfillment.subtotal for fulfillment in fulfillments)
        if total > MAX_TOTAL:
            raise HTTPException(status_code=409, detail="Order total exceeds the supported amount")

        order = Order(
            buyer_id=buyer_id,
            idempotency_key=idempotency_key,
            request_hash=request_hash,
            total_price=total,
            currency="USD",
            payment_method=data.payment_method,
            fulfillments=fulfillments,
            **data.delivery.model_dump(),
        )
        session.add(order)
        for entry in cart:
            session.delete(entry)
        session.flush()
        return buyer_detail(order)


@router.get("/buyer/orders", response_model=Page[BuyerOrderSummary])
def list_buyer_orders(buyer: Buyer, page: PageNumber = 1, page_size: PageSize = 20):
    owned = select(Order).where(Order.buyer_id == buyer["id"])
    with Session(engine) as session:
        total = session.scalar(select(func.count()).select_from(owned.subquery()))
        orders = session.scalars(
            owned.options(ORDER_GRAPH).order_by(Order.created_at.desc(), Order.id.desc())
            .offset((page - 1) * page_size).limit(page_size)
        )
        return {"items": [buyer_summary(order) for order in orders], "total": total, "page": page, "page_size": page_size}


@router.get("/buyer/orders/{order_id}", response_model=BuyerOrderDetail)
def get_buyer_order(order_id: ResourceId, buyer: Buyer):
    with Session(engine) as session:
        order = session.scalar(
            select(Order).where(Order.id == order_id, Order.buyer_id == buyer["id"]).options(ORDER_GRAPH)
        )
        if order is None:
            raise HTTPException(status_code=404, detail="Order not found")
        return buyer_detail(order)


@router.get("/seller/orders", response_model=Page[SellerFulfillment])
def list_seller_orders(
    seller: Seller, status: FulfillmentStatus | None = None, page: PageNumber = 1, page_size: PageSize = 20,
):
    owned = select(OrderFulfillment).where(OrderFulfillment.seller_id == seller["id"])
    if status is not None:
        owned = owned.where(OrderFulfillment.status == status)
    with Session(engine) as session:
        total = session.scalar(select(func.count()).select_from(owned.subquery()))
        rows = session.execute(
            owned.add_columns(Order.currency).join(Order, Order.id == OrderFulfillment.order_id)
            .options(selectinload(OrderFulfillment.items))
            .order_by(OrderFulfillment.created_at.desc(), OrderFulfillment.id.desc())
            .offset((page - 1) * page_size).limit(page_size)
        )
        items = [
            SellerFulfillment(**FulfillmentRead.model_validate(fulfillment).model_dump(), currency=currency)
            for fulfillment, currency in rows
        ]
        return {"items": items, "total": total, "page": page, "page_size": page_size}


def owned_fulfillment(session: Session, fulfillment_id: int, seller_id: int, *, lock: bool = False):
    query = (
        select(OrderFulfillment, Order)
        .join(Order, Order.id == OrderFulfillment.order_id)
        .where(OrderFulfillment.id == fulfillment_id, OrderFulfillment.seller_id == seller_id)
        .options(selectinload(OrderFulfillment.items))
    )
    if lock:
        query = query.with_for_update(of=OrderFulfillment)
    row = session.execute(query).one_or_none()
    if row is None:
        raise HTTPException(status_code=404, detail="Fulfillment not found")
    return row


def seller_detail(fulfillment: OrderFulfillment, order: Order) -> SellerFulfillmentDetail:
    return SellerFulfillmentDetail(
        **FulfillmentRead.model_validate(fulfillment).model_dump(),
        currency=order.currency,
        delivery=Delivery.model_validate(order),
    )


@router.get("/seller/orders/{fulfillment_id}", response_model=SellerFulfillmentDetail)
def get_seller_order(fulfillment_id: ResourceId, seller: Seller):
    with Session(engine) as session:
        return seller_detail(*owned_fulfillment(session, fulfillment_id, seller["id"]))


@router.patch("/seller/orders/{fulfillment_id}/status", response_model=SellerFulfillmentDetail)
def update_fulfillment_status(fulfillment_id: ResourceId, data: FulfillmentStatusUpdate, seller: Seller):
    with Session(engine) as session, session.begin():
        fulfillment, order = owned_fulfillment(session, fulfillment_id, seller["id"], lock=True)
        if data.status not in TRANSITIONS.get(fulfillment.status, ()):
            raise HTTPException(status_code=409, detail=f"Cannot change {fulfillment.status} to {data.status}")

        updated_at = datetime.now(timezone.utc)
        if data.status == "CANCELLED":
            products = lock_products(session, [item.product_id for item in fulfillment.items])
            for item in fulfillment.items:
                product = products[item.product_id]
                restored = product.stock_quantity + item.quantity
                if restored > MAX_INTEGER:
                    raise HTTPException(status_code=409, detail=f"Restoring {item.product_name} would exceed the stock limit")
                product.stock_quantity = restored
            fulfillment.cancelled_at = updated_at

        fulfillment.status = data.status
        fulfillment.updated_at = updated_at
        session.flush()
        return seller_detail(fulfillment, order)
