from app.handlers.common import fallback_router
from app.handlers.common import router as common_router
from app.handlers.dispatcher import router as dispatcher_router
from app.handlers.registration import router as registration_router
from app.handlers.report import router as report_router

__all__ = [
    "common_router",
    "dispatcher_router",
    "fallback_router",
    "registration_router",
    "report_router",
]
