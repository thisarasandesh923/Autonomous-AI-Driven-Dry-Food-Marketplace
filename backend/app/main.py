
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import os
from sqlalchemy import text

from app.db.database import engine
from app.routers.auth import router as auth_router
from app.routers.orders import router as orders_router
from app.routers.seller import router as seller_router
from app.routers.buyer import router as buyer_router
from app.routers.products import router as products_router

# Create FastAPI application
app = FastAPI(
    title="DryLeaf API",
    description="Autonomous AI-Driven Dry Food Marketplace Backend",
    version="1.0.0"
)


app.add_middleware(
    CORSMiddleware,
    allow_origins=[origin.strip() for origin in os.getenv(
        "CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
    ).split(",") if origin.strip()],
    allow_methods=["GET", "POST", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type", "Idempotency-Key", "Idempotency-Replay-Only"],
)

# Register API Routers
app.include_router(auth_router)
app.include_router(seller_router)
app.include_router(buyer_router)
app.include_router(products_router)
app.include_router(orders_router)

# Home Endpoint
@app.get("/")
def home():
    return {
        "message": "DryLeaf Backend is running!"
    }


# Database Connection Test
@app.get("/db-check")
def check_database():
    with engine.connect() as connection:
        result = connection.execute(
            text("SELECT current_database()")
        )

        return {
            "status": "connected",
            "database": result.scalar()
        }
