
from pydantic import BaseModel, EmailStr, Field
from typing import Annotated, Literal

NewPassword = Annotated[str, Field(min_length=8, max_length=128, repr=False)]


class UserRegister(BaseModel):
    name: str = Field(min_length=1, max_length=100)

    email: EmailStr

    password: NewPassword

    role: Literal["buyer", "seller"]


class UserLogin(BaseModel):
    email: EmailStr
    password: str = Field(repr=False)
