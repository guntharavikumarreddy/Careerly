import sys
from contextlib import asynccontextmanager
from datetime import datetime, timedelta
from threading import Thread
from urllib.parse import urlsplit

from apscheduler.schedulers.background import BackgroundScheduler
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import func, select

from .config import ALLOW_DEMO, ROOT, SYNC
from .database import Base, Session, engine
from .models import Job, now
from .routers import assistant, interviews, jobs, resumes, users, voice
from .services.feed import bootstrap, refresh
from .services.narrator import warm_up


@asynccontextmanager
async def lifespan(app):
    Base.metadata.create_all(engine)
    bootstrap()
    if "--test" not in sys.argv and sys.platform == "win32":
        Thread(target=warm_up, daemon=True).start()
    scheduler = BackgroundScheduler()
    if SYNC:
        with Session() as db:
            last = db.scalar(select(func.max(Job.synced)).where(Job.owner_id.is_(None)))
        due = max(1, (last + timedelta(hours=6) - now()).total_seconds()) if last else 1
        scheduler.add_job(
            refresh,
            "interval",
            hours=6,
            next_run_time=datetime.now() + timedelta(seconds=due),
            max_instances=1,
        )
        scheduler.start()
    yield
    if scheduler.running:
        scheduler.shutdown(wait=False)
    engine.dispose()


app = FastAPI(
    title="Careerly",
    version="1.0",
    lifespan=lifespan,
    docs_url="/api/docs",
    openapi_url="/api/openapi.json",
    redoc_url=None,
)


@app.middleware("http")
async def safety(request: Request, call_next):
    if request.method not in ("GET", "HEAD", "OPTIONS"):
        origin = request.headers.get("origin")
        if origin and urlsplit(origin).netloc != request.headers.get("host"):
            return JSONResponse({"detail": "Open Careerly in its original tab."}, status_code=403)
        if int(request.headers.get("content-length") or "0") > 5500000:
            return JSONResponse({"detail": "Maximum file size is 5 MB."}, status_code=413)
    response = await call_next(request)
    if request.url.path.startswith("/api"):
        response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    return response


@app.exception_handler(RequestValidationError)
async def invalid(request, exc):
    error = exc.errors()[0]
    return JSONResponse(
        status_code=422,
        content={
            "detail": str(error["loc"][-1]).replace("_", " ").capitalize()
            + " — "
            + error["msg"].replace("Value error, ", "")
        },
    )


@app.get("/api/health")
def health(request: Request):
    return {
        "name": "Careerly",
        "status": "ok",
        "demo": ALLOW_DEMO,
        "session": "careerly" in request.cookies,
    }


for module in (users, resumes, jobs, interviews, assistant, voice):
    app.include_router(module.router, prefix="/api")

dist = ROOT.parent / "frontend" / "dist"
if dist.exists():
    app.mount("/", StaticFiles(directory=dist, html=True), name="frontend")
