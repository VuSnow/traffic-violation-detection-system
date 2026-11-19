"""Imports every module that defines tables, so that ``Base.metadata`` holds them all, for Alembic and the tests.
Each part that adds tables adds its module here."""

from tvd_review.accounts import models as accounts_models  # noqa: F401
