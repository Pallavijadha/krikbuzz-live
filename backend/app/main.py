
import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.core.config import settings
from app.api.routes import (
    health,
    auth,
    auth_test,
    matches,
    balls,
    websocket,
    predictions,
    chat,
    ask,
)
from app.services.simulator import run_demo_simulator
from app.services.commentary import run_commentary_worker
from app.services.websocket_manager import manager


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Start Redis Pub/Sub.
    await manager.start()

    simulator_task = None
    commentary_task = None

    if settings.RUN_SIMULATOR:
        # Start the demo cricket simulator.
        simulator_task = asyncio.create_task(
            run_demo_simulator()
        )

        # Start the independent AI commentary worker.
        commentary_task = asyncio.create_task(
            run_commentary_worker("demo")
        )

        print("Demo cricket simulator started.")
        print("AI commentary worker started.")

    else:
        print("Demo cricket simulator disabled on this instance.")
        print("AI commentary worker disabled on this instance.")

    print("Krikbuzz Redis Pub/Sub started.")

    yield

    # Stop background tasks safely.
    background_tasks = [
        task
        for task in (simulator_task, commentary_task)
        if task is not None
    ]

    for task in background_tasks:
        task.cancel()

    for task in background_tasks:
        try:
            await task
        except asyncio.CancelledError:
            pass

    # Close Redis connections.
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

# Temporary authentication testing APIs
app.include_router(
    auth_test.router,
    prefix="/api/auth",
    tags=["Authentication Testing"],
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
