
import asyncio
import json
import os
import time
import urllib.request
import urllib.error
from datetime import datetime
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

try:
    import websockets
except ImportError:
    websockets = None


# =========================================================
# CONFIGURATION
# =========================================================

ROOT = Path(__file__).resolve().parent

BACKEND_URL = os.getenv(
    "TEST_BACKEND_URL", "http://127.0.0.1:8001"
).rstrip("/")

FRONTEND_URL = os.getenv(
    "TEST_FRONTEND_URL", "http://localhost:3001"
).rstrip("/")

MATCH_ID = os.getenv("TEST_MATCH_ID", "demo")

CLIENT_COUNT = 50
WS_TEST_SECONDS = 15

REPORT_DIR = ROOT / "test_reports"
REPORT_DIR.mkdir(exist_ok=True)

results = []


# =========================================================
# REPORTING
# =========================================================

def record(name, passed, message="", duration=None):
    results.append({
        "test": name,
        "status": "PASS" if passed else "FAIL",
        "message": str(message),
        "duration_seconds": duration
    })

    status = "PASS" if passed else "FAIL"
    print(f"[{status}] {name}: {message}")


# =========================================================
# HTTP HELPERS
# =========================================================

def request(method, path, body=None, headers=None, timeout=15):
    url = BACKEND_URL + path

    data = None
    request_headers = headers or {}

    if body is not None:
        data = json.dumps(body).encode("utf-8")
        request_headers["Content-Type"] = "application/json"

    req = urllib.request.Request(
        url,
        data=data,
        headers=request_headers,
        method=method
    )

    start = time.time()

    try:
        with urllib.request.urlopen(req, timeout=timeout) as response:
            raw = response.read().decode("utf-8")
            duration = time.time() - start

            try:
                payload = json.loads(raw)
            except json.JSONDecodeError:
                payload = raw

            return response.status, payload, duration

    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8", errors="replace")

        try:
            payload = json.loads(raw)
        except json.JSONDecodeError:
            payload = raw

        return exc.code, payload, time.time() - start

    except Exception as exc:
        return None, str(exc), time.time() - start


def frontend_request():
    start = time.time()

    try:
        req = urllib.request.Request(
            FRONTEND_URL,
            headers={"User-Agent": "Krikbuzz-Test/1.0"}
        )

        with urllib.request.urlopen(req, timeout=20) as response:
            return (
                response.status,
                time.time() - start,
                len(response.read())
            )

    except Exception as exc:
        return None, time.time() - start, str(exc)


# =========================================================
# FRONTEND AND BACKEND TESTS
# =========================================================

def test_frontend():
    status, duration, size = frontend_request()

    record(
        "Frontend availability",
        status == 200,
        f"HTTP={status}, response={size}",
        duration
    )


def test_backend():
    status, payload, duration = request("GET", "/openapi.json")

    record(
        "Backend OpenAPI",
        status == 200 and isinstance(payload, dict),
        f"HTTP={status}",
        duration
    )

    return payload if isinstance(payload, dict) else {}


def test_health(openapi):
    paths = openapi.get("paths", {})

    health_paths = [
        path for path in paths
        if "health" in path.lower()
    ]

    if not health_paths:
        record(
            "Health endpoint discovery",
            False,
            "No health route found in OpenAPI"
        )
        return

    for path in health_paths:
        if "get" not in paths[path]:
            continue

        status, payload, duration = request("GET", path)

        record(
            f"Health: {path}",
            status == 200,
            f"HTTP={status}",
            duration
        )


def test_match():
    status, payload, duration = request(
        "GET", f"/api/matches/{MATCH_ID}"
    )

    record(
        "Match details",
        status == 200 and isinstance(payload, dict),
        f"HTTP={status}",
        duration
    )

    status, balls, duration = request(
        "GET",
        f"/api/matches/{MATCH_ID}/balls?since=0&limit=20"
    )

    valid = status == 200

    record(
        "Match ball feed",
        valid,
        f"HTTP={status}",
        duration
    )

    if valid:
        print("    Ball response:", str(balls)[:300])

        if isinstance(balls, dict):
            print(
                "    Available response keys:",
                list(balls.keys())
            )


def test_api_discovery(openapi):
    print("\n========== DISCOVERED API ROUTES ==========")

    paths = openapi.get("paths", {})

    for path, methods in paths.items():
        for method in methods:
            if method.lower() in (
                "get", "post", "put", "patch", "delete"
            ):
                print(f"{method.upper():7} {path}")

    print("\nTotal API paths:", len(paths))


# =========================================================
# WEBSOCKET TEST: 50 SIMULTANEOUS CLIENTS
# =========================================================

def make_ws_url():
    base = BACKEND_URL.replace("https://", "wss://")
    base = base.replace("http://", "ws://")

    start_sequence = int(
        os.getenv("TEST_WS_SINCE", "25448")
    )

    return (
        f"{base}/ws"
        f"?matchId={MATCH_ID}&since={start_sequence}"
    )

async def websocket_client(client_number):
    url = make_ws_url()

    try:
        async with websockets.connect(
            url,
            open_timeout=15,
            close_timeout=5,
            ping_interval=20,
            ping_timeout=20,
            max_size=2**20
        ) as ws:

            messages = []
            deadline = time.monotonic() + WS_TEST_SECONDS

            while time.monotonic() < deadline:
                remaining = deadline - time.monotonic()

                try:
                    raw = await asyncio.wait_for(
                        ws.recv(),
                        timeout=max(0.1, remaining)
                    )

                    try:
                        event = json.loads(raw)
                    except json.JSONDecodeError:
                        event = {"raw": raw}

                    messages.append(event)

                except asyncio.TimeoutError:
                    break

            ball_events = [
                event for event in messages
                if isinstance(event, dict)
                and event.get("type") == "ball"
            ]

            sequences = [
                event.get("seq")
                for event in ball_events
                if isinstance(event.get("seq"), int)
            ]

            return {
                "client": client_number,
                "connected": True,
                "messages": len(messages),
                "balls": len(ball_events),
                "sequences": sequences,
                "error": None
            }

    except Exception as exc:
        return {
            "client": client_number,
            "connected": False,
            "messages": 0,
            "balls": 0,
            "sequences": [],
            "error": str(exc)
        }


async def test_50_clients():
    if websockets is None:
        record(
            "50 WebSocket clients",
            False,
            "Install websockets: pip install websockets"
        )
        return

    print(
        f"\nConnecting {CLIENT_COUNT} clients simultaneously..."
    )

    start = time.time()

    tasks = [
        websocket_client(i + 1)
        for i in range(CLIENT_COUNT)
    ]

    client_results = await asyncio.gather(*tasks)

    duration = time.time() - start

    connected = [
        item for item in client_results
        if item["connected"]
    ]

    failed = [
        item for item in client_results
        if not item["connected"]
    ]

    receiving = [
        item for item in connected
        if item["balls"] > 0
    ]

    total_events = sum(
        item["balls"] for item in connected
    )

    print("\n========== WEBSOCKET RESULTS ==========")
    print("Requested clients:", CLIENT_COUNT)
    print("Connected clients:", len(connected))
    print("Failed connections:", len(failed))
    print("Clients receiving ball events:", len(receiving))
    print("Total ball events received:", total_events)
    print("Test duration:", round(duration, 2), "seconds")

    if failed:
        print("\nFailed client examples:")
        for item in failed[:5]:
            print(item["client"], item["error"])

    record(
        "50 simultaneous WebSocket connections",
        len(connected) == CLIENT_COUNT,
        f"{len(connected)}/{CLIENT_COUNT} connected",
        duration
    )

    record(
        "WebSocket ball event delivery",
        len(receiving) > 0,
        f"{len(receiving)} clients received ball events"
    )

    record(
        "WebSocket delivery to all clients",
        len(receiving) == CLIENT_COUNT,
        f"{len(receiving)}/{CLIENT_COUNT} received ball events"
    )


# =========================================================
# OPENAPI GET ROUTE SMOKE TESTS
# =========================================================

def test_discovered_get_routes(openapi):
    paths = openapi.get("paths", {})

    print("\n========== SAFE GET ROUTE TESTS ==========")

    skipped = 0

    for path, methods in paths.items():
        if "get" not in methods:
            continue

        # Avoid routes requiring path parameters.
        if "{" in path:
            skipped += 1
            continue

        # Avoid downloading documentation or schema repeatedly.
        if path in ("/openapi.json", "/docs", "/redoc"):
            continue

        status, payload, duration = request("GET", path)

        # 401/403 may be expected for protected endpoints.
        passed = status in (200, 401, 403)

        record(
            f"GET {path}",
            passed,
            f"HTTP={status}",
            duration
        )

    print("Skipped parameterized routes:", skipped)


# =========================================================
# MAIN
# =========================================================

async def main():
    print("=" * 60)
    print("KRIKBUZZ LIVE - ASSIGNMENT TEST RUNNER")
    print("=" * 60)

    print("Backend:", BACKEND_URL)
    print("Frontend:", FRONTEND_URL)
    print("Match:", MATCH_ID)
    print("WebSocket clients:", CLIENT_COUNT)

    print("\n========== FRONTEND ==========")
    test_frontend()

    print("\n========== BACKEND ==========")
    openapi = test_backend()

    if openapi:
        test_health(openapi)
        test_api_discovery(openapi)
        test_discovered_get_routes(openapi)
        test_match()

        await test_50_clients()

    else:
        print("Backend unavailable. Further tests skipped.")

    passed = sum(
        1 for item in results
        if item["status"] == "PASS"
    )

    failed = sum(
        1 for item in results
        if item["status"] == "FAIL"
    )

    report = {
        "application": "Krikbuzz Live",
        "timestamp": datetime.now().isoformat(),
        "backend": BACKEND_URL,
        "frontend": FRONTEND_URL,
        "match_id": MATCH_ID,
        "websocket_clients_requested": CLIENT_COUNT,
        "passed": passed,
        "failed": failed,
        "results": results
    }

    filename = (
        "assignment_test_"
        + datetime.now().strftime("%Y%m%d_%H%M%S")
        + ".json"
    )

    report_path = REPORT_DIR / filename

    report_path.write_text(
        json.dumps(report, indent=4),
        encoding="utf-8"
    )

    print("\n" + "=" * 60)
    print("FINAL TEST SUMMARY")
    print("=" * 60)
    print("Passed:", passed)
    print("Failed:", failed)
    print("Total:", len(results))
    print("Report:", report_path)

    if failed:
        print("\nSome tests failed. Review the report.")
    else:
        print("\nAll executed tests passed.")


if __name__ == "__main__":
    asyncio.run(main())
