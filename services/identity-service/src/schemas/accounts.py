from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field, StringConstraints


class SignUp(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
    email: EmailStr
    password: str = Field(min_length=10, max_length=200)


class SignIn(BaseModel):
    email: EmailStr  # so a password typed in the wrong field is never saved
    password: str


class User(BaseModel):
    user_id: UUID
    name: str
    email: str
