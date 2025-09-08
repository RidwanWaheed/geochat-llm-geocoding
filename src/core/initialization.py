"""
Database initialization and data loading utilities
"""

import asyncio
from pathlib import Path
import structlog
from typing import Optional

from .database import init_database, get_async_session
from .config import get_settings
from data.repositories.poi_repository import POIRepository
from data.repositories.embedding_repository import EmbeddingRepository

logger = structlog.get_logger(__name__)


async def initialize_database() -> None:
    """Initialize database connection and run migrations if needed"""
    logger.info("Initializing database connection")
    init_database()
    
    # Test database connection
    try:
        async with get_async_session() as session:
            poi_repo = POIRepository(session)
            count = await poi_repo.count()
            logger.info(f"Database connection successful. POI count: {count}")
    except Exception as e:
        logger.error(f"Database connection failed: {e}")
        raise


async def check_data_loaded() -> bool:
    """Check if POI data has been loaded into the database"""
    try:
        async with get_async_session() as session:
            poi_repo = POIRepository(session)
            count = await poi_repo.count()
            return count > 0
    except Exception as e:
        logger.error(f"Error checking data: {e}")
        return False


async def get_database_stats() -> dict:
    """Get database statistics for monitoring"""
    try:
        async with get_async_session() as session:
            poi_repo = POIRepository(session)
            embedding_repo = EmbeddingRepository(session)
            
            poi_count = await poi_repo.count()
            poi_types = await poi_repo.get_poi_types()
            embedding_stats = await embedding_repo.get_embedding_stats()
            
            return {
                "poi_count": poi_count,
                "poi_types_count": len(poi_types),
                "poi_types": poi_types[:10],  # First 10 types
                "embeddings": embedding_stats
            }
    except Exception as e:
        logger.error(f"Error getting database stats: {e}")
        return {"error": str(e)}


async def startup_sequence() -> dict:
    """Complete startup sequence for the application"""
    logger.info("Starting GeoChat application startup sequence")
    
    startup_info = {
        "database_initialized": False,
        "data_loaded": False,
        "ready": False,
        "stats": {}
    }
    
    try:
        # 1. Initialize database
        await initialize_database()
        startup_info["database_initialized"] = True
        
        # 2. Check if data is loaded
        data_loaded = await check_data_loaded()
        startup_info["data_loaded"] = data_loaded
        
        if not data_loaded:
            logger.warning("No POI data found in database. Run the import script:")
            logger.warning("python scripts/import_karlsruhe_data.py")
        
        # 3. Get database statistics
        stats = await get_database_stats()
        startup_info["stats"] = stats
        
        # 4. Application ready
        startup_info["ready"] = data_loaded
        
        if startup_info["ready"]:
            logger.info("GeoChat application startup completed successfully", 
                       poi_count=stats.get("poi_count", 0))
        else:
            logger.warning("GeoChat application started but no data available")
            
    except Exception as e:
        logger.error(f"Startup sequence failed: {e}")
        startup_info["error"] = str(e)
    
    return startup_info


def suggest_next_steps(startup_info: dict) -> None:
    """Suggest next steps based on startup results"""
    if not startup_info.get("database_initialized"):
        print("❌ Database initialization failed")
        print("   → Check PostgreSQL is running: docker-compose up -d postgres")
        print("   → Run migrations: alembic upgrade head")
        return
    
    if not startup_info.get("data_loaded"):
        print("⚠️  Database is ready but no POI data found")
        print("   → Import Karlsruhe data: python scripts/import_karlsruhe_data.py")
        return
    
    if startup_info.get("ready"):
        stats = startup_info.get("stats", {})
        print(f"✅ GeoChat is ready!")
        print(f"   → POIs loaded: {stats.get('poi_count', 0)}")
        print(f"   → POI types: {stats.get('poi_types_count', 0)}")
        print("   → API available at: http://localhost:8000/docs")
        return