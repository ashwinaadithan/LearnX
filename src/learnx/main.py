from contextlib import asynccontextmanager
from fastapi import FastAPI, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
import structlog

from learnx.config import settings
from learnx.core.container import get_container
from learnx.infrastructure.database.session import init_db
from learnx.api.middleware import LoggingMiddleware, ExceptionHandlerMiddleware
from learnx.api.routes import auth, planner, lesson, assessment, plan

# Configure structured logging
structlog.configure(
    processors=[
        structlog.stdlib.filter_by_level,
        structlog.stdlib.add_logger_name,
        structlog.stdlib.add_log_level,
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.StackInfoRenderer(),
        structlog.processors.format_exc_info,
        structlog.processors.UnicodeDecoder(),
        structlog.processors.JSONRenderer()
    ],
    context_class=dict,
    logger_factory=structlog.stdlib.LoggerFactory(),
    cache_logger_on_first_use=True,
)

logger = structlog.get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Application lifespan manager.
    Handles startup and shutdown procedures.
    """
    # Startup
    logger.info("application_starting", version=settings.app_version)
    
    try:
        # Initialize database
        init_db()
        logger.info("database_initialized")
        
        # Initialize container
        container = get_container()
        await container.initialize()
        logger.info("container_initialized")
        
        # Initialize agents
        from learnx.agents import (
            PlannerAgent,
            TeacherAgent,
            AssessmentAgent,
            ValidatorAgent,
            RetrieverAgent
        )
        
        # Create agents and add to container
        model_router = container.model_router
        
        planner_agent = PlannerAgent(model_router)
        teacher_agent = TeacherAgent(model_router)
        assessment_agent = AssessmentAgent(model_router)
        validator_agent = ValidatorAgent(model_router)
        retriever_agent = RetrieverAgent(model_router)
        
        # Store in container for service layer
        container._agents = {
            "planner": planner_agent,
            "teacher": teacher_agent,
            "assessment": assessment_agent,
            "validator": validator_agent,
            "retriever": retriever_agent
        }
        
        # Reinitialize services with agents
        from learnx.services import (
            AuthService,
            PlannerService,
            LessonService,
            AssessmentService
        )
        
        container._services = {
            "auth": AuthService(
                user_repo=container.get_repository("user"),
                cache=container.redis
            ),
            "planner": PlannerService(
                plan_repo=container.get_repository("plan"),
                user_repo=container.get_repository("user"),
                planner_agent=planner_agent
            ),
            "lesson": LessonService(
                lesson_repo=container.get_repository("lesson"),
                plan_repo=container.get_repository("plan"),
                teacher_agent=teacher_agent,
                retriever_agent=retriever_agent,
                vector_store=container.milvus,
                cache=container.redis
            ),
            "assessment": AssessmentService(
                assessment_repo=container.get_repository("assessment"),
                lesson_repo=container.get_repository("lesson"),
                assessment_agent=assessment_agent
            )
        }
        
        logger.info("application_ready")
        
        yield
        
    except Exception as e:
        logger.error("startup_failed", error=str(e), exc_info=True)
        raise
    
    # Shutdown
    logger.info("application_shutting_down")
    
    try:
        container = get_container()
        await container.shutdown()
        logger.info("application_shutdown_complete")
    except Exception as e:
        logger.error("shutdown_error", error=str(e))


# Create FastAPI application
app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="AI-Powered Personalized Learning Platform",
    docs_url="/docs" if settings.debug else None,
    redoc_url="/redoc" if settings.debug else None,
    lifespan=lifespan
)


# Add middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"] if settings.debug else ["https://yourdomain.com"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(ExceptionHandlerMiddleware)
app.add_middleware(LoggingMiddleware)


# Include routers
app.include_router(auth.router)
app.include_router(planner.router)
app.include_router(lesson.router)
app.include_router(assessment.router)
app.include_router(plan.router)


# Health check endpoint
@app.get("/health", status_code=status.HTTP_200_OK)
async def health_check():
    """
    Health check endpoint.
    Returns system health status.
    """
    container = get_container()
    
    health_status = {
        "status": "healthy",
        "version": settings.app_version,
        "environment": settings.environment,
        "models": container.model_router.get_health_status() if container.model_router else {}
    }
    
    return health_status


# Root endpoint
@app.get("/", status_code=status.HTTP_200_OK)
async def root():
    """Root endpoint with API information."""
    return {
        "name": settings.app_name,
        "version": settings.app_version,
        "description": "AI-Powered Personalized Learning Platform",
        "docs": "/docs" if settings.debug else "Contact admin for API documentation"
    }


# Metrics endpoint (Prometheus)
if settings.enable_metrics:
    from prometheus_client import make_asgi_app
    
    metrics_app = make_asgi_app()
    app.mount("/metrics", metrics_app)


def main():
    """Main entry point for running the application."""
    import uvicorn
    
    uvicorn.run(
        "learnx.main:app",
        host=settings.api_host,
        port=settings.api_port,
        reload=settings.api_reload,
        workers=1 if settings.api_reload else settings.api_workers,
        log_level=settings.log_level.lower(),
        access_log=True
    )


if __name__ == "__main__":
    main()
