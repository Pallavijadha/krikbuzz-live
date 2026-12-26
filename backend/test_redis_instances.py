import asyncio
import json
import time
import websockets
from app.db.session import SessionLocal
from app.models.ball import Ball

def latest_seq():
    db = SessionLocal()
    try:
        return db.query(Ball.seq).filter(
            Ball.match_id == "demo"
        ).order_by(Ball.seq.desc()).first()[0]
    finally:
        db.close()

async def main():
    since = latest_seq()
    url = f"ws://127.0.0.1:8002/ws?matchId=demo&since={since}"

    print("Connecting to instance 2...")
    async with websockets.connect(url, open_timeout=10, ping_interval=None) as ws:
        print(f"Connected. Waiting for a new ball after seq {since}...")
        start = time.perf_counter()

        while True:
            message = await asyncio.wait_for(ws.recv(), timeout=12)
            event = json.loads(message)

            if event.get("type") == "ball":
                elapsed = (time.perf_counter() - start) * 1000
                print("Received event:", event)
                print(f"Delivery time: {elapsed:.2f} ms")
                print("Redis cross-instance delivery: PASSED")
                break

asyncio.run(main())
