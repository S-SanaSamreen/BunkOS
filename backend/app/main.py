"""BunkOS FastAPI application factory and routes."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from app.core.config import settings
from app.domains.platform.auth_router import router as auth_router, test_router
from app.domains.platform.router import router as platform_router
from app.domains.station.router import router as station_router
from app.domains.net.router import router as net_router
from app.domains.prc.router import router as prc_router
from app.domains.ind.router import router as ind_router
from app.domains.fin.router import router as fin_router
from app.domains.com.router import router as com_router
from app.domains.enterprise.router import router as enterprise_router
from app.domains.log.router import router as logistics_router
from app.domains.ref.router import router as refinery_router
from app.domains.anl.router import router as analytics_router
from app.domains.trm.router import router as terminal_router


class HealthResponse(BaseModel):
    status: str
    project: str
    version: str
    environment: str


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.PROJECT_NAME,
        version=settings.VERSION,
        openapi_url=f"{settings.API_V1_STR}/openapi.json",
        docs_url=f"{settings.API_V1_STR}/docs",
        redoc_url=f"{settings.API_V1_STR}/redoc",
    )

    # CORS configuration
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Include platform auth and test routers
    app.include_router(auth_router, prefix=settings.API_V1_STR)
    app.include_router(test_router, prefix=settings.API_V1_STR)
    app.include_router(platform_router, prefix=settings.API_V1_STR)
    app.include_router(station_router, prefix=settings.API_V1_STR)
    app.include_router(net_router, prefix=settings.API_V1_STR)
    app.include_router(prc_router, prefix=settings.API_V1_STR)
    app.include_router(ind_router, prefix=settings.API_V1_STR)
    app.include_router(fin_router, prefix=settings.API_V1_STR)
    app.include_router(com_router, prefix=settings.API_V1_STR)
    app.include_router(enterprise_router, prefix=settings.API_V1_STR)
    app.include_router(logistics_router, prefix=settings.API_V1_STR)
    app.include_router(refinery_router, prefix=settings.API_V1_STR)
    app.include_router(analytics_router, prefix=settings.API_V1_STR)
    app.include_router(terminal_router, prefix=settings.API_V1_STR)

    @app.get(f"{settings.API_V1_STR}/health", response_model=HealthResponse, tags=["Health"])
    async def health_check() -> HealthResponse:
        """Health check endpoint for container probes and monitoring."""
        return HealthResponse(
            status="ok",
            project=settings.PROJECT_NAME,
            version=settings.VERSION,
            environment=settings.ENVIRONMENT,
        )

    return app


app = create_app()
