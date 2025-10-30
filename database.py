import logging
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession

from models import Base, User, Product, HealthCheck, Image

logger = logging.getLogger(__name__)

class Settings(BaseSettings):
    db_host: str = "localhost"
    db_port: int = 5432
    db_name: str = "healthcheck_db"
    db_user: str = "postgres"
    db_password: str = "Tushar28"
    host: str = "0.0.0.0"
    port: int = 8080
    
    # S3 Configuration
    s3_bucket_name: str = ""
    aws_region: str = "us-east-1"

    @property
    def database_url(self) -> str:
        # Use SSL only for remote databases (RDS), not localhost
        ssl_param = "" if self.db_host in ["localhost", "127.0.0.1"] else "?ssl=require"
        return f"postgresql+asyncpg://{self.db_user}:{self.db_password}@{self.db_host}:{self.db_port}/{self.db_name}{ssl_param}"

    model_config = SettingsConfigDict(env_file=".env", case_sensitive=False, extra="allow")

settings = Settings()

# Async engine & session with connection timeouts
engine = create_async_engine(
    settings.database_url,
    pool_pre_ping=True,
    pool_size=5,
    max_overflow=10,
    future=True,
    connect_args={
        "timeout": 10,
        "command_timeout": 10  # 10 second query timeout
    }
)
SessionLocal = async_sessionmaker(bind=engine, expire_on_commit=False, class_=AsyncSession)

async def create_tables() -> None:
    """Create all DB tables (async-safe for asyncpg)."""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    logger.info("Database tables created successfully.")