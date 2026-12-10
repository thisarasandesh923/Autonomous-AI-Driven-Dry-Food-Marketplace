
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select, update
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.dependencies import require_role
from app.db.database import engine
from app.models.product import Product
from app.schemas.product import (
    ProductAvailabilityUpdate,
    ProductCreate,
    ProductRead,
    ProductUpdate,
)
from app.schemas.seller import SellerDashboardRead, SellerDashboardSummary, SellerProductList


router = APIRouter(
    prefix="/seller",
    tags=["Seller"]
)


@router.get("/dashboard", response_model=SellerDashboardRead)
def seller_dashboard(
    current_user: dict = Depends(require_role("seller"))
):
    # Ownership comes exclusively from the verified account, never query input.
    # Derive totals from the same rows so inventory and counts share a snapshot.
    with Session(engine) as session:
        products = session.scalars(
            select(Product)
            .where(Product.seller_id == current_user["id"])
            .order_by(Product.id)
        ).all()
        return SellerDashboardRead(
            message="Welcome to Seller Dashboard!",
            user=current_user,
            snapshot_at=datetime.now(timezone.utc),
            summary=SellerDashboardSummary(
                total_products=len(products),
                available_packs=sum(product.stock_quantity for product in products),
            ),
            inventory=[ProductRead.model_validate(product) for product in products],
            unavailable={
                "profile": "Business profiles are not configured.",
                "approvals": "Product approval status is not recorded.",
                "currency": "Product currency is not configured.",
                "low_stock": "Restock thresholds are not configured.",
                "orders": "Order reporting is not connected.",
                "revenue": "Revenue reporting is not connected.",
                "forecast": "A forecasting data source has not been connected.",
            },
        )


@router.get("/products", response_model=SellerProductList)
def list_products(current_user: dict = Depends(require_role("seller"))):
    with Session(engine) as session:
        products = session.scalars(
            select(Product)
            .where(Product.seller_id == current_user["id"])
            .order_by(Product.id.desc())
        ).all()
        return SellerProductList(
            items=[ProductRead.model_validate(product) for product in products],
            total=len(products),
        )


@router.post("/products", response_model=ProductRead, status_code=status.HTTP_201_CREATED)
def create_product(
    data: ProductCreate,
    current_user: dict = Depends(require_role("seller"))
):
    values = data.model_dump()
    if values["image_url"] is not None:
        values["image_url"] = str(values["image_url"])

    product = Product(**values, seller_id=current_user["id"])
    with Session(engine) as session:
        session.add(product)
        try:
            session.commit()
        except SQLAlchemyError:
            session.rollback()
            raise

        session.refresh(product)
        return product


def update_owned_product(product_id: int, seller_id: int, values: dict) -> ProductRead:
    # Update only supplied columns; do not write inventory from a stale product snapshot.
    statement = (
        update(Product)
        .where(Product.id == product_id, Product.seller_id == seller_id)
        .values(**values)
        .returning(Product)
    )
    with Session(engine) as session, session.begin():
        product = session.scalar(statement)
        if product is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")
        return ProductRead.model_validate(product)


@router.patch("/products/{product_id}", response_model=ProductRead)
def patch_product(
    product_id: int, data: ProductUpdate, current_user: dict = Depends(require_role("seller"))
):
    values = data.model_dump()
    if values.get("image_url") is not None:
        values["image_url"] = str(values["image_url"])
    return update_owned_product(product_id, current_user["id"], values)


@router.patch("/products/{product_id}/availability", response_model=ProductRead)
def patch_product_availability(
    product_id: int,
    data: ProductAvailabilityUpdate,
    current_user: dict = Depends(require_role("seller")),
):
    return update_owned_product(product_id, current_user["id"], data.model_dump())
