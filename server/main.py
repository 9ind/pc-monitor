"""FastAPI application entry point."""

import logging
import os
from contextlib import asynccontextmanager
from pathlib import Path

from apscheduler.schedulers.background import BackgroundScheduler
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from aggregator import run_aggregation_for_today
from api import heartbeat, machines
from database import init_db

logger = logging.getLogger(__name__)

BASE_DIR = Path(__file__).parent
scheduler = BackgroundScheduler()


@asynccontextmanager
async def lifespan(app: FastAPI):
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    init_db()
    scheduler.add_job(
        run_aggregation_for_today,
        "cron",
        minute=5,
        id="hourly_aggregation",
    )
    scheduler.start()
    logger.info("PC Monitor Server started")
    yield
    scheduler.shutdown(wait=False)
    logger.info("PC Monitor Server stopped")


app = FastAPI(title="PC Monitor Server", version="1.0.0", lifespan=lifespan)

app.include_router(heartbeat.router, prefix="/api", tags=["heartbeat"])
app.include_router(machines.router, prefix="/api", tags=["machines"])

templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))
static_dir = BASE_DIR / "static"
if static_dir.exists():
    app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")


@app.get("/", response_class=HTMLResponse)
async def dashboard(request: Request):
    return templates.TemplateResponse("dashboard.html", {"request": request})


@app.get("/health")
async def health():
    return {"status": "ok"}
