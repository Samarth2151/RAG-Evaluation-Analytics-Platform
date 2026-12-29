from fastapi import APIRouter

from app.api.v1.analytics import router as analytics_router
from app.api.v1.chat import router as chat_router
from app.api.v1.comparisons import router as comparisons_router
from app.api.v1.documents import router as documents_router
from app.api.v1.evaluations import router as evaluations_router
from app.api.v1.experiments import router as experiments_router
from app.api.v1.health import router as health_router
from app.api.v1.jobs import router as jobs_router
from app.api.v1.models import router as models_router
from app.api.v1.readiness import router as readiness_router
from app.api.v1.reports import router as reports_router
from app.api.v1.system import router as system_router

api_router = APIRouter()
api_router.include_router(analytics_router, tags=["analytics"])
api_router.include_router(chat_router, tags=["chat"])
api_router.include_router(comparisons_router, tags=["model comparisons"])
api_router.include_router(documents_router, tags=["documents"])
api_router.include_router(evaluations_router)
api_router.include_router(experiments_router, tags=["experiments"])
api_router.include_router(health_router, tags=["health"])
api_router.include_router(jobs_router, tags=["background jobs"])
api_router.include_router(models_router, tags=["models"])
api_router.include_router(readiness_router, tags=["health"])
api_router.include_router(reports_router, tags=["reports"])
api_router.include_router(system_router, tags=["system"])
