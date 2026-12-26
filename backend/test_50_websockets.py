import asyncio
import json
import time

import websockets
from app.db.session import SessionLocal
from app.models.ball import Ball

MATCH_ID = "demo"
CLIENT_COUNT = 50
WS_URL = f"ws://127.0.0.1:8001/ws?matchId={MATCH_ID}"

def get_latest_seq():
    db = SessionLocal()
    try:
        return db.query(Ball.seq).filter(
            Ball.match_id == MATCH_ID
        ).order_by(Ball.seq.desc()).first()[0]
    finally:
        db.close()

async def connect_client(since):
    return await websockets.connect(
        f"{WS_URL}&since={since}",
        open_timeout=10,
        ping_interval=None
    )

async def receive_next_ball(ws):
    while True:
        message = await asyncio.wait_for(ws.recv(), timeout=12)
        event = json.loads(message)
        if event.get("type") == "ball":
            return event, time.perf_counter()

async def main():
    since = get_latest_seq()
    print(f"Starting sequence: {since}")
    print(f"Connecting {CLIENT_COUNT} WebSocket clients...")

    sockets = []
    try:
        sockets = await asyncio.gather(*[
            connect_client(since) for _ in range(CLIENT_COUNT)
        ])
        print(f"Connected: {len(sockets)}/{CLIENT_COUNT}")
        print("Waiting for the next live ball...")

        results = await asyncio.gather(*[
            receive_next_ball(ws) for ws in sockets
        ])

        events = [item[0] for item in results]
        arrival_times = [item[1] for item in results]
        sequences = [event.get("seq") for event in events]

        spread_ms = (max(arrival_times) - min(arrival_times)) * 1000

        print("\n========== 50 CLIENT TEST ==========")
        print(f"Clients received: {len(events)}/{CLIENT_COUNT}")
        print(f"Unique ball sequences: {sorted(set(sequences))}")
        print(f"Delivery spread: {spread_ms:.2f} ms")
        print(f"Same ball received by all: {len(set(sequences)) == 1}")
        print(f"Within 1 second: {spread_ms <= 1000}")
        print("====================================")

    finally:
        if sockets:
            await asyncio.gather(
                *(ws.close() for ws in sockets),
                return_exceptions=True
            )

asyncio.run(main())
