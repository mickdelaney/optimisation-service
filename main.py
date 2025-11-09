"""
Marketing Bandit Optimization Service
FastAPI application for multi-armed and contextual bandit inference
"""
from fastapi import FastAPI, HTTPException, Depends, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from contextlib import asynccontextmanager
import time
from typing import Optional
import logging

from api.routes import bandit_router, health_router
from api.tenants import tenant_router
from core.config import settings
from core.database import engine, get_db
from core.monitoring import metrics, log_request_metrics
from models import database_models

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager for startup/shutdown events"""
    # Startup
    logger.info("Starting Marketing Bandit Service")
    logger.info(f"Environment: {settings.ENVIRONMENT}")
    
    # Create database tables
    database_models.Base.metadata.create_all(bind=engine)
    logger.info("Database tables initialized")
    
    # Initialize metrics
    metrics.startup()
    logger.info("Metrics initialized")
    
    yield
    
    # Shutdown
    logger.info("Shutting down Marketing Bandit Service")
    metrics.shutdown()


# Initialize FastAPI app
app = FastAPI(
    title="Marketing Bandit Optimization Service",
    description="Multi-armed and contextual bandit algorithms for marketing optimization",
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs" if settings.ENVIRONMENT != "production" else None,
    redoc_url="/redoc" if settings.ENVIRONMENT != "production" else None,
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Request timing middleware
@app.middleware("http")
async def add_process_time_header(request: Request, call_next):
    """Add request timing and logging"""
    start_time = time.time()
    
    response = await call_next(request)
    
    process_time = time.time() - start_time
    response.headers["X-Process-Time"] = str(process_time)
    
    # Log metrics
    log_request_metrics(
        method=request.method,
        path=request.url.path,
        status_code=response.status_code,
        duration=process_time
    )
    
    return response


# Exception handler
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """Global exception handler for unhandled errors"""
    logger.error(f"Unhandled exception: {exc}", exc_info=True)
    metrics.increment_error_counter("unhandled_exception")
    
    return JSONResponse(
        status_code=500,
        content={
            "error": "Internal server error",
            "detail": str(exc) if settings.ENVIRONMENT != "production" else "An error occurred"
        }
    )


# Include routers
app.include_router(health_router, tags=["health"])
app.include_router(tenant_router, prefix="/api/v1", tags=["tenants"])
app.include_router(bandit_router, prefix="/api/v1", tags=["bandits"])


@app.get("/")
async def root():
    """Root endpoint"""
    return {
        "service": "Marketing Bandit Optimization Service",
        "version": "1.0.0",
        "status": "running"
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=settings.ENVIRONMENT == "development"
    )
