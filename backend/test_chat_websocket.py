
import asyncio
import json
import websockets


async def test_chat_websocket():
    uri = "ws://127.0.0.1:8001/ws?matchId=demo&since=0"

    print("Connecting to:", uri)

    try:
        async with websockets.connect(uri) as websocket:
            print("WebSocket connected successfully.")
            print("Waiting for events...")

            while True:
                message = await asyncio.wait_for(
                    websocket.recv(),
                    timeout=60,
                )

                event = json.loads(message)

                if event.get("type") == "chat":
                    print("\nLIVE CHAT RECEIVED:")
                    print(json.dumps(event, indent=4))
                    return

                print("Received event:", event.get("type"))

    except asyncio.TimeoutError:
        print("No chat event received within 60 seconds.")

    except Exception as exc:
        print("WebSocket test failed:", type(exc).__name__, str(exc))


if __name__ == "__main__":
    asyncio.run(test_chat_websocket())
