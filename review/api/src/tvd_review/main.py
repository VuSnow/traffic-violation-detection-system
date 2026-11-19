"""The app as uvicorn starts it: ``uvicorn --factory tvd_review.main:build``. Settings come from REVIEW_* variables."""

from fastapi import FastAPI

from tvd_review.app import create_app
from tvd_review.settings import Settings


def build() -> FastAPI:
    return create_app(Settings())
