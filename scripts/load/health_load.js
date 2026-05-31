import http from 'k6/http';
import { check, sleep } from 'k6';

export const options = {
  vus: 10,
  duration: '1m',
};

// Базовые URL можно переопределить переменными окружения,
// что удобно при запуске k6 внутри docker-сети.
const USERS_URL = __ENV.USERS_URL || 'http://localhost:8001';
const ORDERS_URL = __ENV.ORDERS_URL || 'http://localhost:8002';
const PAYMENTS_URL = __ENV.PAYMENTS_URL || 'http://localhost:8003';
const ANALYTICS_URL = __ENV.ANALYTICS_URL || 'http://localhost:8004';

const SERVICES = [
  USERS_URL,
  ORDERS_URL,
  PAYMENTS_URL,
  ANALYTICS_URL,
];

export default function () {
  for (const base of SERVICES) {
    const res = http.get(`${base}/health`);
    check(res, {
      'status is 200': (r) => r.status === 200,
    });
  }
  sleep(1);
}

