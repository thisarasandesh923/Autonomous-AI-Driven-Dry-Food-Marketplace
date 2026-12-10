
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.dependencies import require_role
from app.db.database import engine
from app.models.cart_item import CartItem
from app.models.product import Product
from app.models.user import User
from app.schemas.cart import CartItemAdd, CartItemRead, CartItemUpdate, CartProduct, CartRead


router = APIRouter(
    prefix="/buyer",
    tags=["Buyer"]
)


@router.get("/dashboard")
def buyer_dashboard(
    current_user: dict = Depends(require_role("buyer"))
):
    return {
        "message": "Welcome to Buyer Dashboard!",
        "user": current_user
    }


def cart_item_read(item: CartItem, product: Product) -> CartItemRead:
    return CartItemRead(
        id=item.id,
        product_id=product.id,
        quantity=item.quantity,
        product=CartProduct.model_validate(product),
        unit_price=product.price,
        subtotal=product.price * item.quantity,
    )


def lock_cart_buyer(session: Session, buyer_id: int) -> None:
    """First lock for every cart mutation and checkout."""
    role = session.scalar(select(User.role).where(User.id == buyer_id).with_for_update())
    if role is None:
        raise HTTPException(status_code=401, detail="Buyer session is no longer valid")
    if role != "buyer":
        raise HTTPException(status_code=403, detail="Buyer access required")


def lock_cart_product(session: Session, product_id: int) -> Product:
    product = session.scalar(select(Product).where(Product.id == product_id).with_for_update())
    if product is None:
        raise HTTPException(status_code=404, detail="Product not found")
    return product


def validate_cart_quantity(product: Product, quantity: int) -> None:
    if not product.is_active:
        raise HTTPException(status_code=409, detail="Product is no longer available")
    if quantity > product.stock_quantity:
        raise HTTPException(status_code=409, detail="Requested quantity exceeds available stock")


@router.post("/cart/items", response_model=CartItemRead, status_code=status.HTTP_201_CREATED)
def add_cart_item(
    data: CartItemAdd,
    current_user: dict = Depends(require_role("buyer")),
):
    buyer_id = current_user["id"]

    # Retain the unique-constraint retry for writers outside this protocol.
    for attempt in range(2):
        with Session(engine) as session:
            try:
                with session.begin():
                    lock_cart_buyer(session, buyer_id)
                    product = lock_cart_product(session, data.product_id)
                    item = session.scalar(
                        select(CartItem)
                        .where(CartItem.buyer_id == buyer_id, CartItem.product_id == product.id)
                        .with_for_update()
                    )
                    new_quantity = data.quantity + (item.quantity if item else 0)
                    validate_cart_quantity(product, new_quantity)

                    if item is None:
                        item = CartItem(
                            buyer_id=buyer_id,
                            product_id=product.id,
                            quantity=new_quantity,
                        )
                        session.add(item)
                    else:
                        item.quantity = new_quantity

                    session.flush()
                    result = cart_item_read(item, product)
                return result
            except IntegrityError:
                session.rollback()
                if attempt == 1:
                    raise HTTPException(
                        status_code=status.HTTP_409_CONFLICT,
                        detail="Cart could not be updated; please retry",
                    )


@router.get("/cart", response_model=CartRead)
def get_cart(current_user: dict = Depends(require_role("buyer"))):
    with Session(engine) as session:
        rows = session.execute(
            select(CartItem, Product)
            .join(Product, CartItem.product_id == Product.id)
            .where(CartItem.buyer_id == current_user["id"])
            .order_by(CartItem.id)
        ).all()
        items = [cart_item_read(item, product) for item, product in rows]
        return CartRead(
            items=items,
            total_items=len(items),
            total_quantity=sum(item.quantity for item in items),
            total_price=sum((item.subtotal for item in items), Decimal("0.00")),
        )


def lock_owned_cart_item(session: Session, buyer_id: int, item_id: int) -> tuple[CartItem, Product]:
    if not 1 <= item_id <= 2_147_483_647:
        raise HTTPException(status_code=404, detail="Cart item not found")
    lock_cart_buyer(session, buyer_id)
    owned_item = select(CartItem).where(CartItem.id == item_id, CartItem.buyer_id == buyer_id)
    # The buyer lock stabilizes the association while we acquire the product lock first.
    product_id = session.scalar(owned_item.with_only_columns(CartItem.product_id))
    if product_id is None:
        raise HTTPException(status_code=404, detail="Cart item not found")
    product = lock_cart_product(session, product_id)
    item = session.scalar(owned_item.with_for_update())
    if item is None:
        raise HTTPException(status_code=404, detail="Cart item not found")
    return item, product


@router.patch("/cart/items/{cart_item_id}", response_model=CartItemRead)
def update_cart_item(
    cart_item_id: int,
    data: CartItemUpdate,
    current_user: dict = Depends(require_role("buyer")),
):
    with Session(engine) as session, session.begin():
        item, product = lock_owned_cart_item(session, current_user["id"], cart_item_id)
        validate_cart_quantity(product, data.quantity)
        item.quantity = data.quantity
        return cart_item_read(item, product)


@router.delete("/cart/items/{cart_item_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_cart_item(
    cart_item_id: int,
    current_user: dict = Depends(require_role("buyer")),
):
    with Session(engine) as session, session.begin():
        item, _ = lock_owned_cart_item(session, current_user["id"], cart_item_id)
        session.delete(item)
