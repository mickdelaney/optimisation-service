"""
Health check and monitoring endpoints
"""
from fastapi import APIRouter, Depends, status
from sqlalchemy import text
from sqlalchemy.orm import Session
from core.database import get_db
from datetime import datetime
import logging

logger = logging.getLogger(__name__)

health_router = APIRouter()


@health_router.get("/health", tags=["health"])
async def health_check():
    """
    Basic health check endpoint
    Returns 200 if service is running
    """
    return {
        "status": "healthy",
        "timestamp": datetime.utcnow().isoformat()
    }


@health_router.get("/health/ready", tags=["health"])
async def readiness_check(db: Session = Depends(get_db)):
    """
    Readiness check - verifies database connectivity
    Used by container orchestrators to determine if service is ready
    """
    try:
        # Test database connection
        db.execute(text("SELECT 1"))
        
        return {
            "status": "ready",
            "database": "connected",
            "timestamp": datetime.utcnow().isoformat()
        }
    except Exception as e:
        logger.error(f"Readiness check failed: {e}")
        return {
            "status": "not_ready",
            "database": "disconnected",
            "error": str(e),
            "timestamp": datetime.utcnow().isoformat()
        }, status.HTTP_503_SERVICE_UNAVAILABLE


@health_router.get("/health/live", tags=["health"])
async def liveness_check():
    """
    Liveness check - verifies service is alive
    Used by container orchestrators for restart decisions
    """
    return {
        "status": "alive",
        "timestamp": datetime.utcnow().isoformat()
    }
