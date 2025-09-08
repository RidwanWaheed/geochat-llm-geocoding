from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from datetime import datetime
import asyncio
import os
from dotenv import load_dotenv

from core.initialization import startup_sequence, suggest_next_steps
from core.database import close_database

# Load environment variables
load_dotenv()

def create_app() -> FastAPI:
    """Create and configure FastAPI application"""
    
    app = FastAPI(
        title="GeoChat API",
        description="Natural Language Location Intelligence System",
        version="1.0.0",
        docs_url="/docs",
        redoc_url="/redoc"
    )
    
    # Add CORS middleware
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],  # Configure appropriately for production
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    
    # Application lifecycle events
    @app.on_event("startup")
    async def startup_event():
        """Initialize database and check data on startup"""
        startup_info = await startup_sequence()
        
        # Store startup info in app state for health checks
        app.state.startup_info = startup_info
        
        # Print helpful information
        suggest_next_steps(startup_info)
    
    @app.on_event("shutdown")  
    async def shutdown_event():
        """Clean up database connections on shutdown"""
        await close_database()
    
    # Basic health endpoint
    @app.get("/")
    async def root():
        return {
            "message": "GeoChat API is running",
            "version": "1.0.0",
            "timestamp": datetime.now().isoformat(),
            "docs": "/docs"
        }
    
    @app.get("/health")
    async def health_check():
        startup_info = getattr(app.state, 'startup_info', {})
        
        return {
            "status": "healthy" if startup_info.get("ready", False) else "starting",
            "timestamp": datetime.now().isoformat(),
            "database": {
                "initialized": startup_info.get("database_initialized", False),
                "data_loaded": startup_info.get("data_loaded", False),
                "ready": startup_info.get("ready", False)
            },
            "stats": startup_info.get("stats", {}),
            "environment": {
                "api_host": os.getenv("API_HOST", "0.0.0.0"),
                "api_port": os.getenv("API_PORT", "8000"),
                "log_level": os.getenv("LOG_LEVEL", "INFO")
            }
        }
    
    return app

# Create app instance
app = create_app()

if __name__ == "__main__":
    import uvicorn
    
    host = os.getenv("API_HOST", "0.0.0.0")
    port = int(os.getenv("API_PORT", "8000"))
    
    print(f"Starting GeoChat API on http://{host}:{port}")
    print(f"API Documentation: http://{host}:{port}/docs")
    
    uvicorn.run(
        "main:app",
        host=host,
        port=port,
        reload=True,  # Enable auto-reload for development
        log_level=os.getenv("LOG_LEVEL", "info").lower()
    )
