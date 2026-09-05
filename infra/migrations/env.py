import os
import sys
from logging.config import fileConfig

from alembic import context
from sqlalchemy import engine_from_config, pool

# apps/api isn't on sys.path by default when alembic is invoked from a
# different cwd — resolve it relative to this file rather than relying on
# alembic.ini's prepend_sys_path (which is relative to the invocation cwd).
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "apps", "api"))

from app.adaptive_engine import models as adaptive_engine_models  # noqa: F401,E402
from app.ai_analysis import models as ai_analysis_models  # noqa: F401,E402
from app.analytics import models as analytics_models  # noqa: F401,E402
from app.ai_pipeline import usage_models as ai_pipeline_usage_models  # noqa: F401,E402
from app.announcements import models as announcements_models  # noqa: F401,E402
from app.audit import models as audit_models  # noqa: F401,E402
from app.auth import models as auth_models  # noqa: F401,E402
from app.billing import models as billing_models  # noqa: F401,E402
from app.bookmarks import models as bookmarks_models  # noqa: F401,E402
from app.content import models as content_models  # noqa: F401,E402
from app.coupons import models as coupons_models  # noqa: F401,E402
from app.core.config import get_settings  # noqa: E402
from app.core.db import Base  # noqa: E402
from app.demo import models as demo_models  # noqa: F401,E402
from app.notifications import models as notifications_models  # noqa: F401,E402
from app.platform_settings import models as platform_settings_models  # noqa: F401,E402
from app.recommendations import models as recommendations_models  # noqa: F401,E402
from app.roles_permissions import models as roles_permissions_models  # noqa: F401,E402
from app.support_tickets import models as support_tickets_models  # noqa: F401,E402
from app.milestones import models as milestones_models  # noqa: F401,E402
from app.questions import classification_models as questions_classification_models  # noqa: F401,E402
from app.questions import ingestion_models as questions_ingestion_models  # noqa: F401,E402
from app.questions import models as questions_models  # noqa: F401,E402
from app.questions import source_document_models as questions_source_document_models  # noqa: F401,E402
from app.questions import unified_ai_models as questions_unified_ai_models  # noqa: F401,E402
from app.questions import verification_models as questions_verification_models  # noqa: F401,E402
from app.questions import validation_models as questions_validation_models  # noqa: F401,E402
from app.questions import answer_key_models as questions_answer_key_models  # noqa: F401,E402
from app.students import models as students_models  # noqa: F401,E402
from app.test_templates import models as test_templates_models  # noqa: F401,E402
from app.tests import models as tests_models  # noqa: F401,E402

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata

settings = get_settings()
# configparser's interpolation treats "%" specially (e.g. a URL-encoded
# password like "%40"), so it must be escaped as "%%" going in.
config.set_main_option("sqlalchemy.url", settings.database_url.replace("%", "%%"))


def run_migrations_offline() -> None:
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    with connectable.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
