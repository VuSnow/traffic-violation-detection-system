"""Alembic's entry point. It migrates the database of REVIEW_DATABASE_URL, or the URL a caller put in
``config.attributes["database_url"]``, as the tests do."""

from logging.config import fileConfig

from alembic import context
from sqlalchemy import create_engine, pool

import tvd_review.all_models  # noqa: F401  (puts every table in Base.metadata)
from tvd_review.db import Base, in_app_schemas
from tvd_review.settings import Settings

config = context.config
if "database_url" not in config.attributes:  # run from the command line: print what it does
    fileConfig(config.config_file_name)


def run() -> None:
    if context.is_offline_mode():
        raise SystemExit("Offline migrations are not supported: run them against a database")
    url = config.attributes.get("database_url") or Settings().database_url
    engine = create_engine(url, poolclass=pool.NullPool)
    with engine.connect() as connection:
        context.configure(
            connection=connection, target_metadata=Base.metadata, include_schemas=True, include_name=in_app_schemas
        )
        with context.begin_transaction():
            context.run_migrations()
    engine.dispose()


run()
