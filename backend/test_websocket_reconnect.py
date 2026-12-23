
import asyncio
import json
import websockets

from app.db.session import SessionLocal
from app.models.match import Match


def get_latest_sequence():
    with SessionLocal() as db:
        match = db.get(Match, "demo")
        return match.last_ball_seq


async def test_reconnection():
    saved_seq = get_latest_sequence()

    print(f"Saved sequence before disconnect: {saved_seq}")

    print("Simulating network disconnection for 10 seconds...")
    await asyncio.sleep(10)

    uri = (
        f"ws://127.0.0.1:8001/ws"
        f"?matchId=demo&since={saved_seq}"
    )

    print(f"Reconnecting from sequence {saved_seq}...")

    expected_seq = saved_seq + 1

    try:
        async with websockets.connect(uri) as websocket:
            print("Reconnected successfully!\n")

            for _ in range(4):
                message = await asyncio.wait_for(
                    websocket.recv(),
                    timeout=12,
                )

                data = json.loads(message)
                seq = data.get("seq")

                if data.get("type") != "ball":
                    print("Unexpected event:", data)
                    return

                if seq != expected_seq:
                    print(
                        f"SEQUENCE ERROR: expected {expected_seq}, "
                        f"received {seq}"
                    )
                    return

                print(f"Recovered sequence {seq}: OK")
                expected_seq += 1

            print("\nSUCCESS: Reconnection sequence verified.")

    except asyncio.TimeoutError:
        print("TIMEOUT: Expected delivery was not received.")

    except Exception as error:
        print("Reconnection test failed:", repr(error))


if __name__ == "__main__":
    asyncio.run(test_reconnection())
