from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.user import User


def lock_buyer(session: Session, buyer_id: int) -> None:
    """Serialize cart mutations and checkout before either locks inventory."""
    locked_id = session.scalar(
        select(User.id)
        .where(User.id == buyer_id, User.role == "buyer")
        .with_for_update(key_share=True)
    )
    if locked_id is None:
        raise HTTPException(status_code=401, detail="Buyer account is unavailable")
