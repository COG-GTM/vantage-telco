#!/usr/bin/env python3
"""Write via this machine's signed-in Chrome without copying authentication cookies.

Install the optional writer dependency: python -m pip install 'websocket-client>=1.8,<2'
Then: python tools/control_room/write.py --app https://APP-URL --check
      python tools/control_room/write.py --app https://APP-URL < event.json
"""

import argparse
import json
import sys
import time
from urllib.parse import quote, urlsplit
from urllib.request import Request, urlopen


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--app", required=True)
    parser.add_argument("--cdp", default="http://localhost:29229")
    parser.add_argument("--check", action="store_true", help="Verify write access without creating any event")
    args = parser.parse_args()
    try:
        import websocket
    except ImportError:
        sys.exit("Install the writer dependency: python -m pip install 'websocket-client>=1.8,<2'")
    app = args.app.rstrip("/")
    parsed = urlsplit(app)
    if parsed.scheme not in ("http", "https") or not parsed.netloc or parsed.path not in ("", "/"):
        sys.exit("--app must be the App origin, with no path")
    payload = {} if args.check else json.load(sys.stdin)
    # A separate tab avoids navigating the user's existing work. Chrome itself
    # carries the Devin proxy session; no cookie or credential is read or logged.
    with urlopen(Request(args.cdp + "/json/new?" + quote(app + "/", safe=""), method="PUT"), timeout=15) as res:
        tab = json.load(res)
    sequence = 0
    try:
        with websocket.create_connection(tab["webSocketDebuggerUrl"], timeout=30, suppress_origin=True) as ws:
            def evaluate(expression):
                nonlocal sequence
                sequence += 1
                ws.send(json.dumps({"id": sequence, "method": "Runtime.evaluate", "params": {
                    "expression": expression, "awaitPromise": True, "returnByValue": True}}))
                while True:
                    response = json.loads(ws.recv())
                    if response.get("id") == sequence:
                        if "error" in response or response.get("result", {}).get("exceptionDetails"):
                            raise RuntimeError("Browser evaluation failed; open the App in Chrome and confirm sign-in")
                        return response["result"]["result"].get("value")

            deadline = time.monotonic() + 30
            while time.monotonic() < deadline:
                location = evaluate("({origin:location.origin,ready:document.readyState})")
                if location and location.get("origin") == app and location.get("ready") == "complete":
                    break
                time.sleep(.25)
            else:
                raise RuntimeError("App did not open on its origin. Sign in to Devin and open the App in this Chrome first.")
            endpoint = "/api/writer-check" if args.check else "/api/events"
            result = evaluate("(async()=>{const r=await fetch(" + json.dumps(endpoint) + "," + json.dumps({
                "method": "POST", "headers": {"Content-Type": "application/json", "X-Control-Room-Writer": "1"},
                "body": json.dumps(payload), "credentials": "same-origin"}) + ");return {status:r.status,body:await r.text()};})()")
            if not result or result["status"] != 200:
                raise RuntimeError("Write rejected: " + json.dumps(result))
            print(result["body"])
    finally:
        with urlopen(args.cdp + "/json/close/" + tab["id"], timeout=15):
            pass


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        sys.exit(str(exc))
