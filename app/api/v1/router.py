from fastapi import APIRouter

from app.api.v1.endpoints import control, download, status, upload

api_router = APIRouter()
api_router.include_router(upload.router, tags=["upload"])
api_router.include_router(status.router, tags=["status"])
api_router.include_router(download.router, tags=["download"])
api_router.include_router(control.router, tags=["control"])
