from collections.abc import Collection

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.product import Product
from app.models.user import User


def lock_buyer(session: Session, buyer_id: int) -> None:
    """Serialize cart mutations and checkout before either locks inventory."""
    role = session.scalar(select(User.role).where(User.id == buyer_id).with_for_update(key_share=True))
    if role is None:
        raise HTTPException(status_code=401, detail="Buyer session is no longer valid")
    if role != "buyer":
        raise HTTPException(status_code=403, detail="Buyer access required")


def lock_products(session: Session, product_ids: Collection[int]) -> dict[int, Product]:
    # NO KEY UPDATE serializes inventory writers while permitting FK checks.
    products = session.scalars(
        select(Product)
        .where(Product.id.in_(product_ids))
        .order_by(Product.id)
        .with_for_update(key_share=True)
    )
    return {product.id: product for product in products}
