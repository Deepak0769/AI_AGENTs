from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import JSONResponse
from contextlib import asynccontextmanager
from dotenv import load_dotenv
import logging
import time

# Import routers
from app.routers import (
    itinerary, hotels, weather,
    mood, tasks, fitness, auth
)
from app.routers.hotels import router as hotels_router
from app.routers.chat import router as chat_router
from app.routers.transport import router as transport_router
from app.routers.auth import router as auth_router

# Import services and utilities
from app.config import settings
from app.database import db_manager
from app.cache import cache_manager
from app.services.n8n_service import n8n_service

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(
    level=getattr(logging, settings.LOG_LEVEL),
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager"""
    # Startup
    logger.info("Starting Multi-Agent Chatbot API...")
    
    # Initialize services
    try:
        # Test database connection (SQLite)
        if getattr(db_manager, "_conn", None):
            logger.info("SQLite database connection established")
        else:
            logger.warning("SQLite database connection not available")
        
        # Test cache connection
        if not settings.DEV_MODE:
            cache_healthy = await cache_manager.health_check()
            if cache_healthy:
                logger.info("Cache connection established")
            else:
                logger.warning("Cache connection not available")
        
        logger.info("Multi-Agent Chatbot API started successfully")
    except Exception as e:
        logger.error(f"Error during startup: {e}")
    
    yield
    
    # Shutdown
    logger.info("Shutting down Multi-Agent Chatbot API...")
    try:
        await n8n_service.close()
        logger.info("Services closed successfully")
    except Exception as e:
        logger.error(f"Error during shutdown: {e}")


# Create FastAPI app with lifespan manager
app = FastAPI(
    title=settings.API_TITLE,
    version=settings.API_VERSION,
    description="Multi-Agent Chatbot System with LangChain orchestration",
    lifespan=lifespan
)

# Add security middleware
app.add_middleware(
    TrustedHostMiddleware, 
    allowed_hosts=["localhost", "127.0.0.1", "*.localhost"]
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Rate limiting middleware
@app.middleware("http")
async def rate_limit_middleware(request: Request, call_next):
    """Simple rate limiting middleware"""
    try:
        # Extract user identifier (IP for unauthenticated, user_id for authenticated)
        client_ip = request.client.host if request.client else "unknown"
        user_id = getattr(request.state, 'user_id', client_ip)
        
        # Check rate limit
        current_requests = await cache_manager.increment_rate_limit(user_id)
        
        # Allow up to 100 requests per hour
        if current_requests > 100:
            return JSONResponse(
                status_code=429,
                content={"detail": "Rate limit exceeded. Please try again later."}
            )
        
        response = await call_next(request)
        return response
    
    except Exception as e:
        logger.error(f"Rate limiting error: {e}")
        # Continue without rate limiting if there's an error
        response = await call_next(request)
        return response


# Request timing middleware
@app.middleware("http")
async def timing_middleware(request: Request, call_next):
    """Add request timing"""
    start_time = time.time()
    response = await call_next(request)
    process_time = time.time() - start_time
    response.headers["X-Process-Time"] = str(process_time)
    return response


# Global exception handler
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """Global exception handler"""
    logger.error(f"Unhandled exception: {exc}", exc_info=True)
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error"}
    )


# Include routers

# Authentication
app.include_router(auth_router, prefix="/auth", tags=["Authentication"])

# Multi-agent chat system (new primary functionality)
app.include_router(chat_router, prefix="/api/v1", tags=["Multi-Agent Chat"])

# Legacy routers (existing functionality)
app.include_router(hotels_router, prefix="/api", tags=["hotels"])
app.include_router(itinerary.router, prefix="/itinerary", tags=["itinerary"])
app.include_router(weather.router, prefix="/weather", tags=["weather"])
app.include_router(mood.router, prefix="/mood", tags=["mood"])
app.include_router(tasks.router, prefix="/tasks", tags=["tasks"])

app.include_router(fitness.router, prefix="/fitness", tags=["fitness"])
app.include_router(transport_router, prefix="/api/transport", tags=["transport"])


# Root endpoint
@app.get("/")
async def root():
    """Root endpoint with API information"""
    return {
        "message": "Multi-Agent Chatbot API",
        "version": settings.API_VERSION,
        "description": "AI-powered chatbot system with specialized agents for travel, itinerary planning, and personal assistance",
        "endpoints": {
            "chat": "/api/v1/chat",
            "health": "/api/v1/chat/health",
            "docs": "/docs",
            "redoc": "/redoc"
        }
    }


# Health check endpoint
@app.get("/health")
async def health_check():
    """Simple health check"""
    return {
        "status": "healthy",
        "timestamp": time.time(),
        "version": settings.API_VERSION
    }