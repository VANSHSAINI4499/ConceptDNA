import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import HTTPException as FastAPIHTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.adaptive_engine.router import router as adaptive_engine_router
from app.admin.router import router as admin_router
from app.admin_users.router import router as admin_users_router
from app.ai_analysis.router import router as ai_analysis_router
from app.analytics.router import router as analytics_router
from app.announcements.router import router as announcements_router, student_router as announcements_student_router
from app.audit.router import router as audit_logs_router
from app.auth.router import router as auth_router
from app.billing.router import admin_router as billing_admin_router, router as billing_router
from app.bookmarks.router import router as bookmarks_router
from app.content.router import router as content_router
from app.core.config import get_settings
from app.coupons.router import router as coupons_router
from app.dashboard.router import router as dashboard_router
from app.demo.router import router as demo_router
from app.milestones.router import router as milestones_router
from app.notifications.router import router as notifications_router, student_router as notifications_student_router
from app.platform_settings.router import public_router as platform_settings_public_router, router as platform_settings_router
from app.recommendations.router import router as recommendations_router
from app.recovery_engine.router import router as recovery_router
from app.roles_permissions.router import me_router as roles_permissions_me_router, router as roles_permissions_router
from app.students.router import router as students_router
from app.support_tickets.router import router as support_tickets_router, student_router as support_tickets_student_router
from app.system_health.router import router as system_health_router
from app.test_templates.router import router as test_templates_router
from app.tests.router import attempts_router, mistakes_router, router as tests_router

logger = logging.getLogger("conceptdna")

app = FastAPI(title="ConceptDNA API")

settings = get_settings()
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(FastAPIHTTPException)
async def http_exception_handler(request: Request, exc: FastAPIHTTPException) -> JSONResponse:
    detail = exc.detail
    if isinstance(detail, dict) and "code" in detail and "message" in detail:
        body = detail
    else:
        body = {"code": "error", "message": str(detail)}
    return JSONResponse(status_code=exc.status_code, content=body)


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    errors = exc.errors()
    first = errors[0] if errors else {}
    field = ".".join(str(part) for part in first.get("loc", [])[1:]) or None
    return JSONResponse(
        status_code=422,
        content={
            "code": "validation_error",
            "message": first.get("msg", "Invalid request."),
            "field": field,
        },
    )


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    logger.exception("Unhandled error")
    return JSONResponse(status_code=500, content={"code": "internal_error", "message": "Something went wrong."})


app.include_router(auth_router)
app.include_router(admin_router)
app.include_router(content_router)
app.include_router(dashboard_router)
app.include_router(students_router)
app.include_router(test_templates_router)
app.include_router(bookmarks_router)
app.include_router(tests_router)
app.include_router(attempts_router)
app.include_router(mistakes_router)
app.include_router(analytics_router)
app.include_router(recovery_router)
app.include_router(milestones_router)
app.include_router(demo_router)
app.include_router(billing_router)
app.include_router(billing_admin_router)
app.include_router(coupons_router)
app.include_router(ai_analysis_router)
app.include_router(adaptive_engine_router)
app.include_router(recommendations_router)
app.include_router(notifications_router)
app.include_router(notifications_student_router)
app.include_router(announcements_router)
app.include_router(announcements_student_router)
app.include_router(support_tickets_router)
app.include_router(support_tickets_student_router)
app.include_router(admin_users_router)
app.include_router(roles_permissions_router)
app.include_router(roles_permissions_me_router)
app.include_router(audit_logs_router)
app.include_router(system_health_router)
app.include_router(platform_settings_router)
app.include_router(platform_settings_public_router)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}
