# Тестовый набор для микросервисной системы

Каталог `scripts/tests` содержит набор прикладных сценарных тестов, которые можно запускать напрямую через Python без `pytest`.  
Все тесты пишут логи и итоговый сводный отчет в каталог `tests_output`.

## Файлы

- `common.py` — общие вспомогательные функции (URLs, логирование, assert, docker compose).
- `config.py` — конфигурация тестов (таймауты, количество параллельных заказов и т.п.).
- `e2e_happy_path.py` — сквозной позитивный сценарий: регистрация, логин, заказ, оплата, аналитика.
- `test_health_readiness.py` — проверка `/health`, `/ready`, `/metrics` для всех сервисов.
- `test_idempotency_payments.py` — проверка идемпотентности `POST /payments` по заголовку `Idempotency-Key`.
- `test_analytics_failure.py` — деградация при остановке Analytics: заказы продолжают создаваться.
- `test_payments_failure_retry_cb.py` — отказ Payments, ретраи и восстановление после перезапуска.
- `test_recovery_after_restart.py` — перезапуск всех сервисов и повторный e2e‑сценарий.
- `test_parallel_orders.py` — параллельное создание заказов с помощью `asyncio`.
- `test_rabbitmq_flow.py` — проверка цепочки событий через RabbitMQ и обновления аналитики.
- `test_metrics_collection.py` — проверка сбора метрик и доступности Prometheus targets.
- `run_all_tests.py` — оркестратор, запускающий все тесты и формирующий `tests_output/summary.txt` и `tests_output/summary.md`.

## Запуск

1. Убедитесь, что весь стек запущен:

```bash
docker compose up --build
```

2. Запуск одного теста (пример — e2e):

```bash
python -m scripts.tests.e2e_happy_path
```

3. Запуск полного набора и генерация отчета:

```bash
python -m scripts.tests.run_all_tests
```

Результаты:

- логи по каждому тесту — в `tests_output/*.log`;
- сводка в текстовом виде — `tests_output/summary.txt`;
- сводка в формате Markdown‑таблицы — `tests_output/summary.md` (удобно вставлять в диплом).

