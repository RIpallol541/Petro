import base64
import json
import subprocess
import time
from pathlib import Path

import requests
import websocket


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "screenshots"
EDGE = Path(r"C:\Program Files (x86)\Microsoft\EdgeCore\148.0.3967.96\msedge.exe")
PORT = 9223


class Cdp:
    def __init__(self, ws_url):
        self.ws = websocket.create_connection(ws_url, timeout=20)
        self.seq = 0

    def call(self, method, params=None):
        self.seq += 1
        msg_id = self.seq
        self.ws.send(json.dumps({"id": msg_id, "method": method, "params": params or {}}))
        while True:
            raw = self.ws.recv()
            msg = json.loads(raw)
            if msg.get("id") == msg_id:
                if "error" in msg:
                    raise RuntimeError(f"{method}: {msg['error']}")
                return msg.get("result", {})

    def eval(self, expression, await_promise=False):
        return self.call(
            "Runtime.evaluate",
            {
                "expression": expression,
                "awaitPromise": await_promise,
                "returnByValue": True,
            },
        )

    def navigate(self, url, delay=1.8):
        self.call("Page.navigate", {"url": url})
        time.sleep(delay)

    def screenshot(self, name):
        result = self.call("Page.captureScreenshot", {"format": "png", "fromSurface": True})
        (OUT / name).write_bytes(base64.b64decode(result["data"]))


def wait_for_edge():
    for _ in range(60):
        try:
            tabs = requests.get(f"http://127.0.0.1:{PORT}/json", timeout=1).json()
            if tabs:
                return tabs[0]["webSocketDebuggerUrl"]
        except Exception:
            pass
        time.sleep(0.5)
    raise RuntimeError("Edge DevTools endpoint did not start")


def js_click(selector):
    return f"document.querySelector({json.dumps(selector)})?.click()"


def js_fill(selector, value):
    return (
        f"(() => {{ const el = document.querySelector({json.dumps(selector)}); "
        f"if (el) {{ el.value = {json.dumps(value)}; el.dispatchEvent(new Event('input', {{ bubbles: true }})); "
        f"el.dispatchEvent(new Event('change', {{ bubbles: true }})); }} }})()"
    )


def scroll_to(selector):
    return (
        f"(() => {{ const el = document.querySelector({json.dumps(selector)}); "
        "if (el) el.scrollIntoView({block:'start', inline:'nearest'}); }})()"
    )


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    user_data = ROOT / ".edge-screenshot-profile"
    user_data.mkdir(exist_ok=True)
    proc = subprocess.Popen(
        [
            str(EDGE),
            "--headless=new",
            f"--remote-debugging-port={PORT}",
            f"--user-data-dir={user_data}",
            "--disable-gpu",
            "--hide-scrollbars",
            "about:blank",
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        ws_url = wait_for_edge()
        cdp = Cdp(ws_url)
        cdp.call("Page.enable")
        cdp.call("Runtime.enable")
        cdp.call(
            "Emulation.setDeviceMetricsOverride",
            {"width": 1365, "height": 900, "deviceScaleFactor": 1, "mobile": False},
        )

        cdp.navigate("http://localhost:8080")
        time.sleep(2)
        cdp.screenshot("02_21_frontend_main.png")

        cdp.eval(scroll_to("#services-title"))
        time.sleep(0.8)
        cdp.screenshot("02_22_services_status.png")

        cdp.eval(scroll_to("#auth-title"))
        cdp.eval(js_fill("#email", "demo@petrov.local"))
        cdp.eval(js_fill("#password", "Demo12345"))
        cdp.eval(js_click("#register-btn"))
        time.sleep(1.2)
        cdp.screenshot("02_23_registration.png")

        cdp.eval(js_click("#login-btn"))
        time.sleep(1.2)
        cdp.screenshot("02_24_login.png")

        cdp.eval(js_click("#profile-btn"))
        time.sleep(1.0)
        cdp.screenshot("02_25_profile.png")

        cdp.eval(scroll_to("#create-order-title"))
        cdp.eval(js_fill("#order-amount", "2490.50"))
        cdp.eval(js_fill("#order-currency", "USD"))
        time.sleep(0.5)
        cdp.screenshot("02_26_create_order.png")

        cdp.eval(js_click("#create-order-btn"))
        time.sleep(3.0)
        cdp.screenshot("02_27_order_status.png")

        cdp.eval(js_click("#refresh-order-btn"))
        time.sleep(1.0)
        cdp.eval(scroll_to("#orders-list-title"))
        cdp.eval(js_click("#load-orders-btn"))
        time.sleep(1.0)
        cdp.screenshot("02_28_orders_list.png")

        cdp.eval(scroll_to("#payments-title"))
        cdp.eval(js_fill("#idempotency-key", "demo-payment-key-001"))
        cdp.eval(js_fill("#payment-amount", "2490.50"))
        cdp.eval(js_fill("#payment-currency", "USD"))
        cdp.eval(js_click("#create-payment-btn"))
        time.sleep(1.2)
        cdp.screenshot("02_29_idempotency_first.png")

        cdp.eval(js_click("#repeat-payment-btn"))
        time.sleep(1.2)
        cdp.screenshot("02_30_idempotency_repeat.png")

        cdp.eval(scroll_to("#analytics-title"))
        cdp.eval(js_click("#load-analytics-btn"))
        time.sleep(1.2)
        cdp.screenshot("02_31_analytics_summary.png")

        cdp.navigate("http://localhost:15672")
        cdp.eval(js_fill("input[name='username']", "guest"))
        cdp.eval(js_fill("input[name='password']", "guest"))
        cdp.eval(js_click("input[type='submit'], button[type='submit']"))
        time.sleep(2.0)
        cdp.screenshot("02_32_rabbitmq.png")

        cdp.navigate("http://localhost:9090/targets")
        time.sleep(2.0)
        cdp.screenshot("02_33_prometheus_targets.png")

        cdp.navigate("http://localhost:3000/login")
        time.sleep(1.5)
        cdp.eval(js_fill("input[name='user']", "admin"))
        cdp.eval(js_fill("input[name='password']", "admin"))
        cdp.eval(js_click("button[type='submit']"))
        time.sleep(3.0)
        cdp.eval(js_click("button[aria-label='Skip']"))
        time.sleep(1.0)
        cdp.screenshot("02_34_grafana_dashboard.png")
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()


if __name__ == "__main__":
    main()
