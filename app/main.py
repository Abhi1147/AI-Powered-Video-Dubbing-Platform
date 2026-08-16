"""FastAPI application entrypoint."""
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from starlette.responses import Response

from app.api.v1.router import api_router
from app.config import settings
from app.core.exceptions import AppError
from app.core.logging_config import configure_logging, get_logger
from app.core.tracing import configure_tracing

configure_logging()
logger = get_logger(__name__)

app = FastAPI(
    title="Video Dubbing Platform API",
    description="AI-powered multi-speaker video translation & dubbing platform",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

configure_tracing(app)


@app.exception_handler(AppError)
async def app_error_handler(request: Request, exc: AppError):
    logger.warning("app_error", error_code=exc.error_code, message=exc.message, path=str(request.url))
    return JSONResponse(
        status_code=exc.status_code,
        content={"error_code": exc.error_code, "message": exc.message, "details": exc.details},
    )


@app.get("/health")
def health():
    return {"status": "ok", "service": settings.APP_NAME, "env": settings.ENV}


@app.get("/metrics")
def metrics():
    if not settings.PROMETHEUS_METRICS_ENABLED:
        return JSONResponse(status_code=404, content={"detail": "metrics disabled"})
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)


app.include_router(api_router, prefix=settings.API_PREFIX)
