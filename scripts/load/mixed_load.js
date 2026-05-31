import http from 'k6/http';
import { check, sleep } from 'k6';

export const options = {
  scenarios: {
    health: {
      executor: 'constant-vus',
      vus: 5,
      duration: '2m',
      exec: 'health',
    },
    orders: {
      executor: 'constant-vus',
      vus: 15,
      duration: '2m',
      exec: 'orders',
    },
  },
};

// Базовые URL можно переопределить переменными окружения,
// чтобы из контейнера обращаться к сервисам по внутренним DNS-именам.
const USERS_URL = __ENV.USERS_URL || 'http://localhost:8001';
const ORDERS_BASE_URL = __ENV.ORDERS_URL || 'http://localhost:8002';
const PAYMENTS_URL = __ENV.PAYMENTS_URL || 'http://localhost:8003';
const ANALYTICS_URL = __ENV.ANALYTICS_URL || 'http://localhost:8004';

const SERVICES = [
  USERS_URL,
  ORDERS_BASE_URL,
  PAYMENTS_URL,
  ANALYTICS_URL,
];

const ORDERS_URL = `${ORDERS_BASE_URL.replace(/\/$/, '')}/orders`;

export function setup() {
  const email = __ENV.K6_USER_EMAIL || `k6-mixed-${Date.now()}@test.com`;
  const password = __ENV.K6_USER_PASSWORD || 'secret123';

  http.post(`${USERS_URL.replace(/\/$/, '')}/users/register`, JSON.stringify({ email, password }), {
    headers: { 'Content-Type': 'application/json' },
  });
  const login = http.post(`${USERS_URL.replace(/\/$/, '')}/users/login`, JSON.stringify({ email, password }), {
    headers: { 'Content-Type': 'application/json' },
  });
  return { token: login.json('access_token') };
}

export function health() {
  for (const base of SERVICES) {
    const res = http.get(`${base}/health`);
    check(res, {
      'status is 200': (r) => r.status === 200,
    });
  }
  sleep(1);
}

export function orders(data) {
  const payload = JSON.stringify({
    amount: 15.0 + __ITER,
    currency: 'USD',
  });

  const params = {
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${data.token}`,
    },
  };

  const res = http.post(ORDERS_URL, payload, params);
  check(res, {
    'status is 2xx': (r) => r.status >= 200 && r.status < 300,
  });

  sleep(0.5);
}

