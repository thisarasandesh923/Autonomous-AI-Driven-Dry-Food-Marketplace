from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.schemas.user import NewPassword


class ForgotPassword(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: EmailStr


class ResetPassword(BaseModel):
    model_config = ConfigDict(extra="forbid")
    token: str = Field(min_length=43, max_length=43, pattern=r"^[A-Za-z0-9_-]{43}$", repr=False)
    new_password: NewPassword
    confirm_password: NewPassword


class RecoveryMessage(BaseModel):
    message: str
