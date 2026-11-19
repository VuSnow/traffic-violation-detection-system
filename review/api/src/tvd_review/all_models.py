"""Imports every module that defines tables, so that ``Base.metadata`` holds them all, for Alembic and the tests.
Each part that adds tables adds its module here."""

from tvd_review.accounts import models as accounts_models  # noqa: F401
from tvd_review.cameras import models as cameras_models  # noqa: F401
from tvd_review.cases import models as cases_models  # noqa: F401
from tvd_review.decisions import models as decisions_models  # noqa: F401
from tvd_review.registry import models as registry_models  # noqa: F401
from tvd_review.segments import models as segments_models  # noqa: F401
