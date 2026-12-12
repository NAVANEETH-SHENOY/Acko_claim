"""ClaimDesk backend — FastAPI app factory."""
import asyncio
import contextlib
from contextlib import asynccontextmanager
from datetime import datetime, timedelta

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import config
from app.routers import reference_router, router
from app.seed import create_all


async def _sla_scheduler_loop():
    """Background SLA job (decision 13): runs the same run_sla as the manual
    endpoint on a fixed cadence with wall-clock IST time. OFF by default —
    SLA_SCHEDULER_ENABLED=False until toggled in app/config.py."""
    from app.db import SessionLocal
    from app.services.sla_service import run_sla

    interval = timedelta(hours=config.SLA_INTERVAL_HOURS)
    while True:
        try:
            await asyncio.sleep(interval.total_seconds())
            db = SessionLocal()
            try:
                actions = run_sla(db, datetime.now())
                if actions:
                    for a in actions:
                        print(f"[sla] {a.claim_id} -> {a.action}")
            finally:
                db.close()
        except asyncio.CancelledError:
            raise
        except Exception as exc:  # never let the scheduler kill the app
            print(f"[sla] scheduler error: {exc!r}")


@asynccontextmanager
async def lifespan(app: FastAPI):
    create_all()
    task = None
    if config.SLA_SCHEDULER_ENABLED:
        task = asyncio.create_task(_sla_scheduler_loop())
    yield
    if task:
        task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await task


def create_app() -> FastAPI:
    app = FastAPI(
        title="ClaimDesk API",
        description="Claims backend for the customer app (:3000), ops app (:3001) and the judges' checker.",
        version="0.1.0",
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[config.CUSTOMER_APP_ORIGIN, config.OPS_APP_ORIGIN, config.GARAGE_APP_ORIGIN],
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(router)
    app.include_router(reference_router)
    return app


app = create_app()
