
from sqlalchemy import CheckConstraint, Integer, String, text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"

    __table_args__ = (
        CheckConstraint(
            "role IN ('buyer', 'seller')",
            name="ck_users_role"
        ),
        CheckConstraint("auth_version >= 0", name="ck_users_auth_version_nonnegative"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)

    name: Mapped[str] = mapped_column(String(100))

    email: Mapped[str] = mapped_column(
        String(255),
        unique=True
    )

    hashed_password: Mapped[str] = mapped_column(
        String(255)
    )

    role: Mapped[str] = mapped_column(
        String(10),
        nullable=False
    )

    auth_version: Mapped[int] = mapped_column(Integer, server_default=text("0"))
