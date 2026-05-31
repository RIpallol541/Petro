import http from 'k6/http';
import { check, sleep } from 'k6';

export const options = {
  vus: 20,
  duration: '2m',
};

// Можно переопределить через переменную окружения ORDERS_URL,
// по умолчанию бьём на localhost (когда k6 запускается с хоста).
const BASE_ORDERS_URL = __ENV.ORDERS_URL || 'http://localhost:8002';
const USERS_URL = (__ENV.USERS_URL || 'http://localhost:8001').replace(/\/$/, '');
const ORDERS_URL = `${BASE_ORDERS_URL.replace(/\/$/, '')}/orders`;

export function setup() {
  const email = __ENV.K6_USER_EMAIL || `k6-orders-${Date.now()}@test.com`;
  const password = __ENV.K6_USER_PASSWORD || 'secret123';

  http.post(`${USERS_URL}/users/register`, JSON.stringify({ email, password }), {
    headers: { 'Content-Type': 'application/json' },
  });
  const login = http.post(`${USERS_URL}/users/login`, JSON.stringify({ email, password }), {
    headers: { 'Content-Type': 'application/json' },
  });
  return { token: login.json('access_token') };
}

export default function (data) {
  const payload = JSON.stringify({
    amount: 10.0 + __ITER,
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

