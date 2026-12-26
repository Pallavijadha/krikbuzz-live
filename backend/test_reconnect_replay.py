import asyncio
import json
import websockets

async def main():
    last_seq = 19252
    url = f"ws://127.0.0.1:8002/ws?matchId=demo&since={last_seq}"

    print("Simulating 8 seconds of disconnection...")
    await asyncio.sleep(8)

    received = []

    async with websockets.connect(url, open_timeout=10, ping_interval=None) as ws:
        print("Reconnected to instance 2.")

        while len(received) < 3:
            message = await asyncio.wait_for(ws.recv(), timeout=12)
            event = json.loads(message)

            if event.get("type") == "ball":
                received.append(event["seq"])
                print("Received sequence:", event["seq"])

    expected = list(range(last_seq + 1, last_seq + 4))

    print("\nExpected:", expected)
    print("Received:", received)
    print("Replay continuity:", "PASSED" if received == expected else "FAILED")

asyncio.run(main())
