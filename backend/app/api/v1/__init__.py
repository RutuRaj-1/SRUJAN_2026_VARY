"""Version 1 API router."""

from fastapi import APIRouter

from app.api.v1.application import router as application_router
from app.api.v1.conversation import router as conversation_router
from app.api.v1.discovery import router as discovery_router
from app.api.v1.documents import router as documents_router
from app.api.v1.eligibility import router as eligibility_router
from app.api.v1.health import router as health_router
from app.api.v1.plans import router as plans_router
from app.api.v1.schemes import router as schemes_router
from app.api.v1.sessions import router as sessions_router
from app.api.v1.speech import router as speech_router

api_v1_router = APIRouter(prefix="/api/v1")
api_v1_router.include_router(health_router, tags=["health"])
api_v1_router.include_router(sessions_router, tags=["sessions"])
api_v1_router.include_router(speech_router, tags=["speech"])
api_v1_router.include_router(discovery_router, tags=["discovery"])
api_v1_router.include_router(eligibility_router, tags=["eligibility"])
api_v1_router.include_router(schemes_router, tags=["schemes"])
api_v1_router.include_router(documents_router, tags=["documents"])
api_v1_router.include_router(plans_router, tags=["plans"])
api_v1_router.include_router(conversation_router, tags=["conversation"])
api_v1_router.include_router(application_router, tags=["application"])
