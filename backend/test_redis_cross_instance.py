
import asyncio
import json

import httpx
import websockets

from app.db.session import SessionLocal
from app.models.match import Match


API_URL = "http://127.0.0.1:8001"
WS_URL = "ws://127.0.0.1:8002/ws"


def get_latest_sequence():
    with SessionLocal() as db:
        match = db.get(Match, "demo")
        return match.last_ball_seq


async def test_cross_instance_broadcast():

    last_seq = get_latest_sequence()
    expected_seq = last_seq + 1

    print("Starting sequence:", last_seq)
    print("Connecting WebSocket to Instance 2...")

    uri = f"{WS_URL}?matchId=demo&since={last_seq}"

    try:
        async with websockets.connect(uri) as websocket:

            print("Connected to Instance 2.")

            payload = {
                "striker": "Redis Test Batter",
                "non_striker": "Redis Test Partner",
                "bowler": "Redis Test Bowler",
                "batter_runs": 4,
                "extra_runs": 0,
                "is_wicket": False,
            }

            print("Creating a ball through Instance 1...")

            async with httpx.AsyncClient() as client:
                response = await client.post(
                    f"{API_URL}/api/matches/demo/balls",
                    json=payload,
                    timeout=10,
                )

            print("API status:", response.status_code)

            if response.status_code != 201:
                print("FAILED: Ball creation failed.")
                print(response.text)
                return

            created_ball = response.json()
            target_seq = created_ball["seq"]

            print("Created ball sequence:", target_seq)
            print("Waiting for Redis broadcast...\n")

            while True:
                raw_message = await asyncio.wait_for(
                    websocket.recv(),
                    timeout=15,
                )

                event = json.loads(raw_message)

                seq = event.get("seq")

                if seq != expected_seq:
                    print(
                        "FAILED: Sequence mismatch.",
                        "Expected:", expected_seq,
                        "Received:", seq,
                    )
                    return

                print(
                    f"Received sequence {seq}: "
                    f"{event.get('striker')} - "
                    f"{event.get('total_runs')} runs"
                )

                expected_seq += 1

                if seq == target_seq:

                    if (
                        event.get("striker") == "Redis Test Batter"
                        and event.get("total_runs") == 4
                    ):
                        print(
                            "\nSUCCESS: Instance 2 received "
                            "Instance 1's ball through Redis!"
                        )
                    else:
                        print(
                            "\nFAILED: Received event data "
                            "does not match the created ball."
                        )

                    return

    except asyncio.TimeoutError:
        print("FAILED: Timed out waiting for Redis broadcast.")

    except Exception as error:
        print("FAILED:", repr(error))


if __name__ == "__main__":
    asyncio.run(test_cross_instance_broadcast())
