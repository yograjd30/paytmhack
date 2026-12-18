"""Alembic migration environment."""

from logging.config import fileConfig

from sqlalchemy import engine_from_config, pool

from alembic import context
from app.core.config import get_settings
from app.core.db import Base
from app.modules.audit.models import AuditLog  # noqa: F401
from app.modules.collections.models import RepaymentHoliday  # noqa: F401
from app.modules.consent.models import Consent  # noqa: F401
from app.modules.decisioning.models import Decision, KillSwitch, ModelRecord  # noqa: F401
from app.modules.forecasting.models import Forecast  # noqa: F401
from app.modules.gap_detector.models import GapEvent  # noqa: F401
from app.modules.identity.models import RefreshToken, User  # noqa: F401
from app.modules.ingestion.models import Settlement  # noqa: F401
from app.modules.ledger.models import LedgerAccount, LedgerEntry  # noqa: F401
from app.modules.loans.models import Loan, OutboxEvent  # noqa: F401
from app.modules.merchants.models import Merchant  # noqa: F401
from app.modules.offers.models import Offer  # noqa: F401
from app.modules.repayment.models import Repayment  # noqa: F401

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

settings = get_settings()
if settings.database_url:
    config.set_main_option("sqlalchemy.url", settings.database_url)

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode."""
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
    """Run migrations in 'online' mode."""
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
