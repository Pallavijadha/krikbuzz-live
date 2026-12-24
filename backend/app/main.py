
import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.core.config import settings
from app.api.routes import (
    health,
    auth,
    matches,
    balls,
    websocket,
    predictions,
    chat,
    ask,
)
from app.services.websocket_manager import manager
from app.services.simulator import run_match_simulator
from app.services.commentary import run_commentary_worker


@asynccontextmanager
async def lifespan(app: FastAPI):
    worker_tasks = []

    # Start Redis Pub/Sub first.
    await manager.start()
    print("Krikbuzz Redis Pub/Sub started.")

    # Start background workers only on the primary instance.
    if settings.RUN_SIMULATOR:
        match_id = settings.SIMULATOR_MATCH_ID

        simulator_task = asyncio.create_task(
            run_match_simulator(match_id),
            name=f"simulator-{match_id}",
        )

        commentary_task = asyncio.create_task(
            run_commentary_worker(match_id),
            name=f"commentary-{match_id}",
        )

        worker_tasks.extend([
            simulator_task,
            commentary_task,
        ])

        print(f"Simulator started for match: {match_id}")
        print(f"Commentary worker started for match: {match_id}")

    try:
        yield

    finally:
        # Stop background workers cleanly.
        for task in worker_tasks:
            task.cancel()

        if worker_tasks:
            await asyncio.gather(
                *worker_tasks,
                return_exceptions=True,
            )

        # Close Redis connections after workers stop.
        await manager.stop()

        print("Krikbuzz application stopped.")


app = FastAPI(
    title=settings.APP_NAME,
    version="1.0.0",
    lifespan=lifespan,
)


# Health API
app.include_router(
    health.router,
    prefix="/api",
)

# Authentication APIs
app.include_router(
    auth.router,
    prefix="/api/auth",
    tags=["Authentication"],
)

# Match APIs
app.include_router(
    matches.router,
    prefix="/api/matches",
    tags=["Matches"],
)

# Ball APIs
app.include_router(
    balls.router,
    prefix="/api/matches",
    tags=["Balls"],
)

# Prediction APIs
app.include_router(
    predictions.router,
    prefix="/api/matches",
    tags=["Predictions"],
)

# Chat APIs
app.include_router(
    chat.router,
    prefix="/api/matches",
    tags=["Chat"],
)

# Ask the Match API
app.include_router(
    ask.router,
    prefix="/api/matches",
    tags=["Ask the Match"],
)

# WebSocket
app.include_router(
    websocket.router,
)


@app.get("/")
def root():
    return {
        "message": "Welcome to Krikbuzz Live API"
    }
