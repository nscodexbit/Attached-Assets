import asyncio
from sqlalchemy.ext.asyncio import create_async_engine
from .models import Base
from ..utils.logger import get_logger

logger = get_logger(__name__)


async def run_migrations(database_url: str) -> None:
    logger.info("Running database migrations", database_url=database_url)
    engine = create_async_engine(database_url, echo=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    await engine.dispose()
    logger.info("Database migrations complete")


def run_migrations_sync(database_url: str) -> None:
    asyncio.run(run_migrations(database_url))
