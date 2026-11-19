"""Response bodies shared by every part of the API."""

from pydantic import BaseModel


class ErrorMessage(BaseModel):
    detail: str
