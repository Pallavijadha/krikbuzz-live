
import asyncio
import json

import httpx
import websockets

from app.db.session import SessionLocal
from app.models.match import Match


API_URL = "http://127.0.0.1:8001"
WS_URL = "ws://127.0.0.1:8001/ws"


def get_latest_sequence():
    with SessionLocal() as db:
        match = db.get(Match, "demo")
        return match.last_ball_seq


async def test_manual_broadcast():
    # Start from the latest committed database sequence.
    last_seq = get_latest_sequence()
    expected_seq = last_seq + 1

    uri = f"{WS_URL}?matchId=demo&since={last_seq}"

    print("Starting sequence:", last_seq)
    print("Connecting to WebSocket...")

    try:
        async with websockets.connect(uri) as websocket:
            print("WebSocket connected.")

            payload = {
                "striker": "Manual Test Batter",
                "non_striker": "Manual Test Partner",
                "bowler": "Manual Test Bowler",
                "batter_runs": 2,
                "extra_runs": 0,
                "is_wicket": False,
            }

            print("Creating manual ball through API...")

            async with httpx.AsyncClient() as client:
                response = await client.post(
                    f"{API_URL}/api/matches/demo/balls",
                    json=payload,
                    timeout=10,
                )

            print("API status:", response.status_code)

            if response.status_code != 201:
                print("API error:", response.text)
                return

            created_ball = response.json()
            target_seq = created_ball["seq"]

            print("Manual ball saved with sequence:", target_seq)
            print("\nWaiting for WebSocket events...\n")

            while True:
                message = await asyncio.wait_for(
                    websocket.recv(),
                    timeout=15,
                )

                event = json.loads(message)
                seq = event.get("seq")

                if event.get("type") != "ball":
                    print("Unexpected event:", event)
                    continue

                if seq != expected_seq:
                    print(
                        f"SEQUENCE ERROR: expected {expected_seq}, "
                        f"received {seq}"
                    )
                    return

                print(
                    f"Received sequence {seq}: "
                    f"{event.get('striker')} - "
                    f"{event.get('total_runs')} runs"
                )

                expected_seq += 1

                if seq == target_seq:
                    if event.get("striker") != "Manual Test Batter":
                        print("FAILED: Batter mismatch.")
                        return

                    if event.get("total_runs") != 2:
                        print("FAILED: Runs mismatch.")
                        return

                    print(
                        "\nSUCCESS: Manual API delivery was "
                        "broadcast correctly and in sequence!"
                    )
                    break

    except asyncio.TimeoutError:
        print("TIMEOUT: Expected manual delivery was not received.")

    except Exception as error:
        print("Test failed:", repr(error))


if __name__ == "__main__":
    asyncio.run(test_manual_broadcast())
