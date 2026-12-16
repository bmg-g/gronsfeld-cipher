"""Модели входных данных REST API."""
from typing import Annotated, Literal
from pydantic import BaseModel, ConfigDict, Field, model_validator


class RequestModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class User(RequestModel):
    login: str = Field(min_length=3, max_length=32, pattern=r"^[A-Za-z0-9_.-]+$")
    password: str = Field(min_length=1, max_length=128)


class ChangePasswordRequest(RequestModel):
    old_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=1, max_length=128)


TextType = Literal["user_text", "encrypted_text", "decrypted_text"]
TextContent = Annotated[str, Field(min_length=1, max_length=100_000)]
TextId = Annotated[int, Field(strict=True, ge=1)]
Digit = Annotated[int, Field(strict=True, ge=0, le=9)]


class TextRequest(RequestModel):
    text: TextContent


class CipherRequest(RequestModel):
    # Можно передать текст напрямую или ID собственного сохранённого текста.
    text: TextContent | None = None
    text_id: TextId | None = None
    key: list[Digit] = Field(min_length=1, max_length=1024)

    @model_validator(mode="after")
    def one_source(self):
        if (self.text is None) == (self.text_id is None):
            raise ValueError("Укажите либо text, либо text_id")
        return self
