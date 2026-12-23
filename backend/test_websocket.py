
import asyncio
import json
import websockets

async def test_live_websocket():
    # Set this to the latest sequence number from Step 1.
    last_seq = 356

    uri = (
        f"ws://127.0.0.1:8001/ws"
        f"?matchId=demo&since={last_seq}"
    )

    print(f"Connecting after sequence {last_seq}...")

    try:
        async with websockets.connect(uri) as websocket:
            print("Connected. Waiting for new live deliveries.\n")

            expected_seq = last_seq + 1

            for _ in range(5):
                message = await asyncio.wait_for(
                    websocket.recv(),
                    timeout=12,
                )

                data = json.loads(message)
                seq = data.get("seq")

                print("Received:", data)

                if data.get("type") != "ball":
                    print("Unexpected event type!")
                    return

                if seq != expected_seq:
                    print(
                        f"SEQUENCE ERROR: expected {expected_seq}, "
                        f"received {seq}"
                    )
                    return

                print(f"Sequence {seq}: LIVE DELIVERY OK\n")
                expected_seq += 1

            print("SUCCESS: Five consecutive live deliveries received.")

    except asyncio.TimeoutError:
        print("TIMEOUT: No new delivery received within 12 seconds.")

    except Exception as error:
        print("WebSocket error:", repr(error))


if __name__ == "__main__":
    asyncio.run(test_live_websocket())
