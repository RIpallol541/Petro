# Коммерческая ИС: микросервисная платформа (e-commerce)

Демонстрационная коммерческая платформа: пользователи, заказы, платежи, аналитика. Запуск через Docker Compose без ручных доработок.

## Запуск

```bash
# из корня репозитория
docker compose up --build
```

Миграции выполняются автоматически при старте каждого сервиса (entrypoint). Порты:

- **Users**: 8001  
- **Orders**: 8002  
- **Payments**: 8003  
- **Analytics**: 8004  
- **RabbitMQ Management**: 15672  
- **Prometheus**: 9090  
- **Grafana**: 3000 (admin / admin)

## Миграции (ручной запуск)

При необходимости прогнать миграции вручную:

```bash
# Users
docker compose run --rm -e DATABASE_URL=postgresql+psycopg2://users:users@users-db:5432/users users bash -c "cd /app/svc && alembic upgrade head"

# Orders
docker compose run --rm -e DATABASE_URL=postgresql+psycopg2://orders:orders@orders-db:5432/orders orders bash -c "cd /app/svc && alembic upgrade head"

# Payments
docker compose run --rm -e DATABASE_URL=postgresql+psycopg2://payments:payments@payments-db:5432/payments payments bash -c "cd /app/svc && alembic upgrade head"

# Analytics
docker compose run --rm -e DATABASE_URL=postgresql+psycopg2://analytics:analytics@analytics-db:5432/analytics analytics bash -c "cd /app/svc && alembic upgrade head"
```

## Примеры curl

### 1. Регистрация и логин (Users)

```bash
curl -s -X POST http://localhost:8001/users/register -H "Content-Type: application/json" -d '{"email":"user@example.com","password":"secret"}'
curl -s -X POST http://localhost:8001/users/login   -H "Content-Type: application/json" -d '{"email":"user@example.com","password":"secret"}'
# сохраните access_token из ответа
export TOKEN="<access_token>"
curl -s http://localhost:8001/users/me -H "Authorization: Bearer $TOKEN"
```

### 2. Создание заказа (Orders)

```bash
curl -s -X POST http://localhost:8002/orders -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" -d '{"amount":100.50,"currency":"USD"}'
# сохраните id заказа
curl -s http://localhost:8002/orders -H "Authorization: Bearer $TOKEN"
curl -s http://localhost:8002/orders/<order_id> -H "Authorization: Bearer $TOKEN"
```

### 3. Платёж (Payments) — вызов из Orders с Idempotency-Key

```bash
# Прямой вызов для проверки идемпотентности (тот же Idempotency-Key дважды — тот же ответ)
curl -s -X POST http://localhost:8003/payments \
  -H "Content-Type: application/json" \
  -H "Idempotency-Key: unique-key-123" \
  -d '{"order_id":"<order_id>","amount":100.50,"currency":"USD","user_id":"<user_id>"}'
curl -s http://localhost:8003/payments/<payment_id>
```

### 4. Аналитика

```bash
curl -s http://localhost:8004/analytics/summary
```

### 5. Health / Ready / Metrics

```bash
curl -s http://localhost:8001/health
curl -s http://localhost:8001/ready
curl -s http://localhost:8001/metrics
# Аналогично для 8002, 8003, 8004
```

## Проверка отказоустойчивости

### Analytics недоступна — заказы и платежи работают

```bash
docker stop analytics
# Создание заказа и платёж не должны падать (аналитика получает события асинхронно)
curl -s -X POST http://localhost:8002/orders -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" -d '{"amount":50,"currency":"USD"}'
docker start analytics
```

### Payments недоступна — retry и circuit breaker

```bash
docker stop payments
# Несколько запросов на создание заказа — retry, затем circuit open, ответ 503
curl -s -X POST http://localhost:8002/orders -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" -d '{"amount":50,"currency":"USD"}'
docker start payments
# После восстановления — снова 200/201
```

## Метрики и наблюдаемость

- **Prometheus**: http://localhost:9090 — сбор с `/metrics` сервисов (users, orders, payments, analytics).
- **Grafana**: http://localhost:3000 — логин admin/admin; добавлен datasource Prometheus (http://prometheus:9090).

Метрики в коде: `http_requests_total`, `http_request_duration_seconds`, `errors_total`, `db_errors_total`; в Orders дополнительно `external_requests_total` и circuit breaker. Заголовок `X-Request-ID` прокидывается в запросы и логи.

## E2E сценарий

```bash
# После поднятия стека
pip install httpx
python scripts/e2e_demo.py
```

Скрипт: регистрация → логин → создание заказа → ожидание обновления статуса заказа по событию платежа → запрос сводки аналитики.

## Демонстрация через frontend

Запуск всего стенда:

```bash
docker compose up --build
```

Открыть frontend:

```text
http://localhost:8080
```

Сценарий для скриншотов:

1. открыть главную страницу frontend;
2. проверить статусы сервисов;
3. зарегистрировать пользователя;
4. войти;
5. создать заказ;
6. показать обновление статуса заказа;
7. открыть список заказов;
8. показать идемпотентность платежей;
9. открыть аналитику;
10. открыть RabbitMQ Management;
11. открыть Prometheus;
12. открыть Grafana;
13. остановить Analytics и показать graceful degradation.

Полезные адреса:

- frontend: http://localhost:8080
- RabbitMQ Management: http://localhost:15672
- Prometheus: http://localhost:9090
- Grafana: http://localhost:3000

Проверочные команды:

```bash
python scripts/e2e_demo.py
python scripts/tests/run_all_tests.py
```

## Тесты

```bash
# Из корня репозитория; нужны запущенные БД или тестовые контейнеры
cd services/users && pip install -r requirements.txt && pytest tests -v
cd services/orders && pip install -r requirements.txt && pytest tests -v
cd services/payments && pip install -r requirements.txt && pytest tests -v
cd services/analytics && pip install -r requirements.txt && pytest tests -v
```

## Соответствие теории диплома

| Требование | Реализация в проекте |
|------------|------------------------|
| Декомпозиция по бизнес-контекстам | Четыре сервиса: Users, Orders, Payments, Analytics; границы по доменам. |
| Автономность сервисов | Каждый сервис — отдельный образ, свой процесс, свои зависимости. |
| Изоляция данных | Отдельная PostgreSQL на сервис: users-db, orders-db, payments-db, analytics-db; обмен только через API и события. |
| Высокая доступность / отказоустойчивость | Health/ready, healthcheck в docker-compose, restart: on-failure; таймауты и retry (tenacity) при вызове Payments; circuit breaker (pybreaker) на Orders→Payments. |
| Graceful degradation | При недоступности Analytics создание заказа и платёж не падают; события публикуются в RabbitMQ, аналитика обрабатывает асинхронно. |
| Наблюдаемость | JSON-логи в stdout; /health, /ready, /metrics; Prometheus + Grafana; X-Request-ID в запросах и логах. |
| Синхронное взаимодействие | Orders вызывает Payments по HTTP (POST /payments) с таймаутом, retry и circuit breaker. |
| Асинхронное взаимодействие | RabbitMQ: Orders публикует OrderCreated; Payments — PaymentSucceeded/PaymentFailed; Orders и Analytics подписаны на очереди, обновляют состояние по событиям. |
| Идемпотентность | Payments: POST /payments с заголовком Idempotency-Key; повтор с тем же ключом возвращает тот же платёж. Analytics: таблица processed_events для идемпотентной обработки событий. |
| Стек | Python 3.11+, FastAPI, SQLAlchemy 2.x, Alembic, PostgreSQL, RabbitMQ, httpx, tenacity, pybreaker, prometheus-client. |

## Структура репозитория (дерево файлов)

```
/
  docker-compose.yml
  .env.example
  README.md
  prometheus/
    prometheus.yml
  grafana/
    provisioning/
      datasources/
        datasources.yml
  libs/
    common/
      __init__.py
      logging.py
      request_id.py
      http_client.py
      messaging.py
      metrics.py
      settings.py
      requirements.txt
  scripts/
    e2e_demo.py
  services/
    users/
      Dockerfile
      entrypoint.sh
      requirements.txt
      alembic.ini
      alembic/
        env.py
        script.py.mako
        versions/
          001_initial_users.py
      app/
        __init__.py
        main.py
        api/
          deps.py
          routers.py
        core/
          settings.py
          security.py
          health.py
          metrics.py
        db/
          models.py
          session.py
      tests/
        conftest.py
        test_users.py
    orders/
      Dockerfile
      entrypoint.sh
      requirements.txt
      alembic.ini
      alembic/
        env.py
        script.py.mako
        versions/
          001_initial_orders.py
      app/
        __init__.py
        main.py
        api/
          deps.py
          routers.py
        core/
          settings.py
          security.py
          health.py
          metrics.py
        db/
          models.py
          session.py
        workers/
          payment_consumer.py
      tests/
        conftest.py
        test_orders.py
    payments/
      Dockerfile
      entrypoint.sh
      requirements.txt
      alembic.ini
      alembic/
        env.py
        script.py.mako
        versions/
          001_initial_payments.py
      app/
        __init__.py
        main.py
        api/
          routers.py
        core/
          settings.py
          health.py
          metrics.py
        db/
          models.py
          session.py
      tests/
        conftest.py
        test_payments.py
    analytics/
      Dockerfile
      entrypoint.sh
      requirements.txt
      alembic.ini
      alembic/
        env.py
        script.py.mako
        versions/
          001_initial_analytics.py
      app/
        __init__.py
        main.py
        api/
          routers.py
        core/
          settings.py
          health.py
          metrics.py
        db/
          models.py
          session.py
        workers/
          event_consumer.py
      tests/
        conftest.py
        test_analytics.py
```
