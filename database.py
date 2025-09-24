import logging
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession

from models import Base, User, Product, HealthCheck

logger = logging.getLogger(__name__)

class Settings(BaseSettings):
    database_url: str = "postgresql+asyncpg://postgres:Tushar28@localhost:5432/healthcheck_db"
    host: str = "127.0.0.1"
    port: int = 8080

    model_config = SettingsConfigDict(env_file=".env", case_sensitive=False)

settings = Settings()

# Async engine & session
engine = create_async_engine(
    settings.database_url,
    pool_pre_ping=True,
    pool_size=5,
    max_overflow=10,
    future=True,
)
SessionLocal = async_sessionmaker(bind=engine, expire_on_commit=False, class_=AsyncSession)

async def create_tables() -> None:
    """Create all DB tables (async-safe for asyncpg)."""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    logger.info("Database tables created successfully.")