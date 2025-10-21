from alembic import command
from alembic.config import Config
import structlog

logger = structlog.get_logger(__name__)


def run_migrations():
    """Run all pending migrations."""
    alembic_cfg = Config("alembic.ini")
    command.upgrade(alembic_cfg, "head")
    logger.info("migrations_applied")


def create_migration(message: str):
    """Create a new migration."""
    alembic_cfg = Config("alembic.ini")
    command.revision(alembic_cfg, autogenerate=True, message=message)
    logger.info("migration_created", message=message)


def downgrade_migration(revision: str = "-1"):
    """Downgrade to a specific revision."""
    alembic_cfg = Config("alembic.ini")
    command.downgrade(alembic_cfg, revision)
    logger.info("migration_downgraded", revision=revision)