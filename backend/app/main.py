
import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.api.routes import (
    health,
    auth,
    matches,
    balls,
    websocket,
    predictions,
    chat,
    commentary,
    ask,
    admin,
)
from app.services.websocket_manager import manager
from app.services.simulator import run_match_simulator
from app.services.commentary import run_commentary_worker


@asynccontextmanager
async def lifespan(app: FastAPI):
    worker_tasks = []

    await manager.start()
    print("Krikbuzz Redis Pub/Sub started.")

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
        for task in worker_tasks:
            task.cancel()

        if worker_tasks:
            await asyncio.gather(
                *worker_tasks,
                return_exceptions=True,
            )

        await manager.stop()
        print("Krikbuzz application stopped.")


app = FastAPI(
    title=settings.APP_NAME,
    version="1.0.0",
    lifespan=lifespan,
)

# Allow the local Next.js frontend to access the backend.
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3001",
        "http://127.0.0.1:3001",
          "https://krikbuzz-frontend-kofu.onrender.com",
       
       
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


app.include_router(health.router, prefix="/api")

app.include_router(
    auth.router,
    prefix="/api/auth",
    tags=["Authentication"],
)

app.include_router(
    matches.router,
    prefix="/api/matches",
    tags=["Matches"],
)

app.include_router(
    balls.router,
    prefix="/api/matches",
    tags=["Balls"],
)

app.include_router(
    predictions.router,
    prefix="/api/matches",
    tags=["Predictions"],
)

app.include_router(
    chat.router,
    prefix="/api/matches",
    tags=["Chat"],
)

app.include_router(
    commentary.router,
    prefix="/api/matches",
)

app.include_router(
    ask.router,
    prefix="/api/matches",
    tags=["Ask the Match"],
)

app.include_router(
    admin.router,
    prefix="/api/admin",
    tags=["Admin"],
)

app.include_router(websocket.router)


@app.get("/")
def root():
    return {
        "message": "Welcome to Krikbuzz Live API"
    }


app.include_router(admin.router, prefix="/api", tags=["Matches"])
