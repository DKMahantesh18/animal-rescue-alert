from app.routes.auth import router as auth_router
from app.routes.reports import router as reports_router
from app.routes.rescue import router as rescue_router

__all__ = ["auth_router", "reports_router", "rescue_router"]
