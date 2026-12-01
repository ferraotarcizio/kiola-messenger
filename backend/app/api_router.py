"""Central API router — aggregates all module routers."""

from fastapi import APIRouter

from app.modules.admin.router import router as admin_router
from app.modules.ai_infra.router import router as ai_infra_router
from app.modules.billing.router import router as billing_router
from app.modules.dashboard.router import router as dashboard_router
from app.modules.institutions.router import router as institutions_router
from app.modules.messaging.kit_router import router as kit_router
from app.modules.messaging.router import router as messaging_router
from app.modules.providers.router import router as providers_router
from app.modules.rag_infra.router import router as rag_infra_router
from app.modules.users.router import router as users_router

api_router = APIRouter()
api_router.include_router(admin_router)
api_router.include_router(users_router)
api_router.include_router(institutions_router)
api_router.include_router(billing_router)
api_router.include_router(messaging_router)
api_router.include_router(kit_router)
api_router.include_router(providers_router)
api_router.include_router(rag_infra_router)
api_router.include_router(ai_infra_router)
api_router.include_router(dashboard_router)
