import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from app.api.routers import auth, hosts, monitoring, projects, reports, requests, system, users
from app.core.config import get_settings
from app.core.errors import register_error_handlers
from app.core.i18n import localize_json_responses
from app.db.pool import close_pool, init_pool
from app.scheduler import jobs

settings = get_settings()
logging.basicConfig(level=settings.log_level.upper(), format="%(asctime)s %(levelname)-7s %(name)s: %(message)s")
for noisy in ("httpx", "apscheduler.executors.default"):
    logging.getLogger(noisy).setLevel(logging.WARNING)
log = logging.getLogger("hostmonitor")


@asynccontextmanager
async def lifespan(_: FastAPI):
    await init_pool()
    if settings.healthcheck_enabled:
        jobs.start()
    try:
        yield
    finally:
        jobs.shutdown()
        await close_pool()


app = FastAPI(
    title="HostMonitor — АИС учета серверного оборудования",
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/api/docs",
    openapi_url="/api/openapi.json",
    redoc_url=None,
)
# локализация detail в JSON-ответах; добавляется раньше GZip, чтобы видеть несжатое тело
app.add_middleware(BaseHTTPMiddleware, dispatch=localize_json_responses)
app.add_middleware(GZipMiddleware, minimum_size=1024)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type", "X-API-Token", "Accept-Language"],
)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "same-origin")
    return response


register_error_handlers(app)
for module in (system, auth, users, projects, hosts, monitoring, requests, reports):
    app.include_router(module.router)
app.include_router(auth.root_router)


# Раздача собранного frontend (frontend/dist), если Nginx не используется
@app.get("/{full_path:path}", include_in_schema=False)
async def spa(full_path: str):
    if full_path.startswith("api/"):
        return JSONResponse({"detail": "Ресурс не найден"}, status_code=404)
    dist = settings.frontend_dist_path.resolve()
    index = dist / "index.html"
    candidate = (dist / full_path).resolve()
    if full_path and candidate.is_file() and candidate.is_relative_to(dist):
        return FileResponse(candidate)
    if index.is_file():
        return FileResponse(index, headers={"Cache-Control": "no-cache"})
    return JSONResponse(
        {"detail": "Frontend не собран. Выполните сборку (см. README) или откройте /api/docs."},
        status_code=404,
    )
