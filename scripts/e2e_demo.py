#!/usr/bin/env python3
"""
E2E demo: register -> login -> create order -> (payment processed async) -> check order status.
Run when stack is up: docker compose up -d && sleep 15 && python scripts/e2e_demo.py
"""
import os
import time
import httpx

USERS_URL = os.getenv("USERS_URL", "http://localhost:8001")
ORDERS_URL = os.getenv("ORDERS_URL", "http://localhost:8002")
PAYMENTS_URL = os.getenv("PAYMENTS_URL", "http://localhost:8003")
ANALYTICS_URL = os.getenv("ANALYTICS_URL", "http://localhost:8004")


def main():
    # trust_env=False отключает системные HTTP(S)_PROXY, чтобы запросы на localhost не шли через корпоративный прокси
    with httpx.Client(trust_env=False, timeout=5.0) as client:
        print("1. Register user...")
        r = client.post(f"{USERS_URL}/users/register", json={"email": "e2e@test.com", "password": "secret123"})
        if r.status_code == 400:
            # Допускаем повторный запуск сценария: если пользователь уже существует — это не ошибка
            try:
                body = r.json()
            except Exception:
                body = {"raw": r.text}
            if body.get("detail") == "Email already registered":
                print("   User already registered, continue")
            else:
                r.raise_for_status()
        else:
            r.raise_for_status()
            print("   OK:", r.json())

        print("2. Login...")
        r = client.post(f"{USERS_URL}/users/login", json={"email": "e2e@test.com", "password": "secret123"})
        r.raise_for_status()
        token = r.json()["access_token"]
        print("   OK, got token")

        headers = {"Authorization": f"Bearer {token}"}

        print("3. Create order...")
        r = client.post(f"{ORDERS_URL}/orders", json={"amount": 99.99, "currency": "USD"}, headers=headers)
        r.raise_for_status()
        order = r.json()
        order_id = order["id"]
        print("   OK:", order_id, "status:", order["status"])

        print("4. Wait for payment event and order status update (async)...")
        for _ in range(15):
            time.sleep(1)
            r = client.get(f"{ORDERS_URL}/orders/{order_id}", headers=headers)
            r.raise_for_status()
            data = r.json()
            if data["status"] in ("paid", "failed"):
                print("   Order status:", data["status"])
                break
        else:
            print("   (timeout waiting for status change; check RabbitMQ/consumers)")

        print("5. Analytics summary...")
        try:
            r = client.get(f"{ANALYTICS_URL}/analytics/summary")
            r.raise_for_status()
            print("   ", r.json())
        except Exception as exc:  # noqa: BLE001
            # Допускаем отключённую аналитику: сценарий не должен падать,
            # просто фиксируем, что сводка недоступна.
            print(f"   Analytics not available ({type(exc).__name__}: {exc})")

        print("Done.")

if __name__ == "__main__":
    main()
