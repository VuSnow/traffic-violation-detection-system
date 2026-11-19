"""Response bodies shared by every part of the API."""

from pydantic import BaseModel


class ErrorMessage(BaseModel):
    detail: str


def error_responses(*codes: int) -> dict[int | str, dict[str, object]]:
    """The error answers a route documents, all ErrorMessage."""
    return {code: {"model": ErrorMessage} for code in codes}
