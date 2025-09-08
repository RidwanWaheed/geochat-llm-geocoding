from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from sqlalchemy import event
from sqlalchemy.engine import Engine
from typing import AsyncGenerator
import structlog

from .config import get_settings

logger = structlog.get_logger(__name__)

# Global variables for database connection
engine = None
async_session_factory = None


def init_database() -> None:
    """Initialize database connection"""
    global engine, async_session_factory
    
    settings = get_settings()
    
    # Create async engine
    engine = create_async_engine(
        settings.database_url,
        pool_size=settings.database_pool_size,
        max_overflow=settings.database_max_overflow,
        pool_pre_ping=settings.database_pool_pre_ping,
        echo=settings.database_echo,
        future=True,
    )
    
    # Create session factory
    async_session_factory = async_sessionmaker(
        engine,
        class_=AsyncSession,
        expire_on_commit=False,
    )
    
    logger.info("Database connection initialized", url=settings.database_url)


async def get_async_session() -> AsyncGenerator[AsyncSession, None]:
    """Get database session for dependency injection"""
    if async_session_factory is None:
        raise RuntimeError("Database not initialized. Call init_database() first.")
    
    async with async_session_factory() as session:
        try:
            yield session
        except Exception as e:
            await session.rollback()
            logger.error("Database session error", error=str(e))
            raise
        finally:
            await session.close()


async def close_database() -> None:
    """Close database connections"""
    global engine
    
    if engine:
        await engine.dispose()
        logger.info("Database connections closed")


# SQLAlchemy event listeners for logging
@event.listens_for(Engine, "connect")
def set_sqlite_pragma(dbapi_connection, connection_record):
    """Set database pragmas on connection"""
    # This is primarily for SQLite, but can be used for PostgreSQL settings too
    pass


@event.listens_for(Engine, "before_cursor_execute")
def receive_before_cursor_execute(conn, cursor, statement, parameters, context, executemany):
    """Log SQL queries in development"""
    settings = get_settings()
    if settings.environment == "development" and settings.database_echo:
        logger.debug("Executing SQL", statement=statement, parameters=parameters)