const API = {
  users: "http://localhost:8001",
  orders: "http://localhost:8002",
  payments: "http://localhost:8003",
  analytics: "http://localhost:8004",
  control: "http://localhost:8005",
};

const services = [
  { key: "users", name: "Users Service", base: API.users },
  { key: "orders", name: "Orders Service", base: API.orders },
  { key: "payments", name: "Payments Service", base: API.payments },
  { key: "analytics", name: "Analytics Service", base: API.analytics },
];

const state = {
  token: localStorage.getItem("petro.jwt") || "",
  email: localStorage.getItem("petro.email") || "",
  latestOrder: null,
  lastPayment: null,
  orderCreating: false,
};

const $ = (id) => document.getElementById(id);

function showToast(message) {
  const toast = $("toast");
  toast.textContent = message;
  toast.classList.add("show");
  window.clearTimeout(showToast.timer);
  showToast.timer = window.setTimeout(() => toast.classList.remove("show"), 3600);
}

function setBusy(button, busy) {
  if (!button) return;
  button.disabled = busy;
}

function formatJson(value) {
  return JSON.stringify(value, null, 2);
}

function authHeaders(extra = {}) {
  return state.token ? { ...extra, Authorization: `Bearer ${state.token}` } : extra;
}

async function requestJson(url, options = {}) {
  const response = await fetch(url, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      ...(options.headers || {}),
    },
  });
  const text = await response.text();
  let body = null;
  try {
    body = text ? JSON.parse(text) : null;
  } catch {
    body = text ? { detail: text } : null;
  }
  if (!response.ok) {
    const message = body?.detail || `${response.status} ${response.statusText}`;
    const error = new Error(Array.isArray(message) ? message.map((item) => item.msg).join("; ") : message);
    error.status = response.status;
    error.body = body;
    throw error;
  }
  return body;
}

function updateAuthView() {
  $("current-email").textContent = state.email || "-";
  $("auth-state").textContent = state.token ? "выполнен вход" : "не выполнен вход";
  $("auth-state").className = `state-pill ${state.token ? "" : "muted"}`;
}

function fillLatestOrder(order) {
  state.latestOrder = order;
  if (!order) {
    $("latest-order").innerHTML = "";
    return;
  }
  $("order-state").textContent = order.status || "создан";
  $("order-state").className = `state-pill ${order.status === "failed" ? "error" : ""}`;
  $("payment-order-id").value = order.id || "";
  $("payment-amount").value = order.amount || $("payment-amount").value;
  $("payment-currency").value = order.currency || "USD";
  $("latest-order").innerHTML = [
    ["id", order.id],
    ["amount", order.amount],
    ["currency", order.currency],
    ["status", order.status],
    ["payment_id", order.payment_id || "-"],
    ["created_at", order.created_at],
  ]
    .map(([key, value]) => `<dt>${key}</dt><dd>${value ?? "-"}</dd>`)
    .join("");
}

function renderServicesSkeleton() {
  $("services-grid").innerHTML = services
    .map(
      (service) => `
        <article class="service-card" id="service-${service.key}">
          <h3>${service.name}</h3>
          <div class="status-lines">
            <div class="status-line"><span>/health</span><strong data-health>не проверено</strong></div>
            <div class="status-line"><span>/ready</span><strong data-ready>не проверено</strong></div>
          </div>
          <span class="state-pill muted" data-status>ожидает</span>
          <div class="button-row" style="margin-top: 12px;">
            <button type="button" data-check-service="${service.key}">Проверить</button>
            <button type="button" class="secondary" data-stop-service="${service.key}">Стоп</button>
            <button type="button" data-start-service="${service.key}">Старт</button>
          </div>
        </article>
      `,
    )
    .join("");
}

async function controlService(key, action) {
  const btn = document.querySelector(`[data-${action}-service="${key}"]`);
  setBusy(btn, true);
  try {
    await fetch(`${API.control}/control/${key}/${action}`, { method: "POST" });
    showToast(`${key} — ${action === "stop" ? "остановлен" : "запущен"}`);
    if (action === "start") await new Promise((r) => setTimeout(r, 2500));
    await checkService(services.find((s) => s.key === key));
  } catch (e) {
    showToast(`Ошибка: ${e.message}`);
  } finally {
    setBusy(btn, false);
  }
}

async function checkEndpoint(url) {
  try {
    const response = await fetch(url, { cache: "no-store" });
    return { ok: response.ok, status: response.status, body: await response.json().catch(() => ({})) };
  } catch (error) {
    return { ok: false, status: "нет ответа", body: { detail: error.message } };
  }
}

async function checkService(service) {
  const card = $(`service-${service.key}`);
  const healthEl = card.querySelector("[data-health]");
  const readyEl = card.querySelector("[data-ready]");
  const statusEl = card.querySelector("[data-status]");
  statusEl.textContent = "проверка";
  statusEl.className = "state-pill warn";

  const [health, ready] = await Promise.all([
    checkEndpoint(`${service.base}/health`),
    checkEndpoint(`${service.base}/ready`),
  ]);

  healthEl.textContent = health.ok ? `доступен (${health.status})` : `ошибка (${health.status})`;
  readyEl.textContent = ready.ok ? `готов (${ready.status})` : `недоступен (${ready.status})`;
  if (health.ok && ready.ok) {
    statusEl.textContent = "готов";
    statusEl.className = "state-pill";
  } else if (health.ok) {
    statusEl.textContent = "доступен";
    statusEl.className = "state-pill warn";
  } else {
    statusEl.textContent = "недоступен";
    statusEl.className = "state-pill error";
  }
}

async function checkAllServices() {
  await Promise.all(services.map(checkService));
  showToast("Проверка сервисов завершена");
}

async function registerUser() {
  const button = $("register-btn");
  setBusy(button, true);
  try {
    const payload = { email: $("email").value, password: $("password").value };
    const user = await requestJson(`${API.users}/users/register`, {
      method: "POST",
      body: JSON.stringify(payload),
    });
    $("auth-output").textContent = formatJson(user);
    showToast("Пользователь зарегистрирован");
  } catch (error) {
    $("auth-output").textContent = formatJson(error.body || { error: error.message });
    showToast(`Регистрация: ${error.message}`);
  } finally {
    setBusy(button, false);
  }
}

async function loginUser() {
  const button = $("login-btn");
  setBusy(button, true);
  try {
    const email = $("email").value;
    const payload = { email, password: $("password").value };
    const result = await requestJson(`${API.users}/users/login`, {
      method: "POST",
      body: JSON.stringify(payload),
    });
    state.token = result.access_token;
    state.email = email;
    localStorage.setItem("petro.jwt", state.token);
    localStorage.setItem("petro.email", state.email);
    $("auth-output").textContent = formatJson(result);
    updateAuthView();
    showToast("Вход выполнен");
  } catch (error) {
    $("auth-output").textContent = formatJson(error.body || { error: error.message });
    showToast(`Вход: ${error.message}`);
  } finally {
    setBusy(button, false);
  }
}

async function loadProfile() {
  try {
    const profile = await requestJson(`${API.users}/users/me`, {
      headers: authHeaders(),
    });
    state.email = profile.email;
    localStorage.setItem("petro.email", state.email);
    $("auth-output").textContent = formatJson(profile);
    updateAuthView();
    showToast("Профиль загружен");
  } catch (error) {
    $("auth-output").textContent = formatJson(error.body || { error: error.message });
    showToast(`Профиль: ${error.message}`);
  }
}

function logoutUser() {
  state.token = "";
  state.email = "";
  localStorage.removeItem("petro.jwt");
  localStorage.removeItem("petro.email");
  updateAuthView();
  showToast("Вы вышли из системы");
}

async function createOrder() {
  if (state.orderCreating) return;
  state.orderCreating = true;
  const button = $("create-order-btn");
  setBusy(button, true);
  try {
    const payload = {
      amount: Number($("order-amount").value),
      currency: $("order-currency").value || "USD",
    };
    const order = await requestJson(`${API.orders}/orders`, {
      method: "POST",
      headers: authHeaders(),
      body: JSON.stringify(payload),
    });
    fillLatestOrder(order);
    showToast(`Заказ создан: ${order.id}`);
    window.setTimeout(refreshLatestOrder, 7000);
  } catch (error) {
    $("order-state").textContent = "ошибка";
    $("order-state").className = "state-pill error";
    fillLatestOrder({ status: error.status || "error", id: error.message });
    showToast(`Заказ: ${error.message}`);
  } finally {
    state.orderCreating = false;
    setBusy(button, false);
  }
}

async function refreshLatestOrder() {
  if (!state.latestOrder?.id || !state.token) {
    showToast("Нет заказа или JWT token");
    return;
  }
  try {
    const order = await requestJson(`${API.orders}/orders/${state.latestOrder.id}`, {
      headers: authHeaders(),
    });
    fillLatestOrder(order);
    showToast(`Статус заказа: ${order.status}`);
  } catch (error) {
    showToast(`Обновление заказа: ${error.message}`);
  }
}

async function loadOrders() {
  const button = $("load-orders-btn");
  setBusy(button, true);
  try {
    const orders = await requestJson(`${API.orders}/orders`, {
      headers: authHeaders(),
    });
    const body = $("orders-table-body");
    body.innerHTML = orders.length
      ? orders
          .map(
            (order) => `
              <tr>
                <td>${order.id}</td>
                <td>${order.amount}</td>
                <td>${order.currency}</td>
                <td>${order.status}</td>
                <td>${order.payment_id || "-"}</td>
                <td>${order.created_at || "-"}</td>
              </tr>
            `,
          )
          .join("")
      : '<tr><td colspan="6" class="empty">Заказов пока нет</td></tr>';
    showToast("Список заказов загружен");
  } catch (error) {
    showToast(`Список заказов: ${error.message}`);
  } finally {
    setBusy(button, false);
  }
}

function newIdempotencyKey() {
  $("idempotency-key").value = crypto.randomUUID();
}

async function createPayment(targetOutputId) {
  const button = targetOutputId === "payment-output-repeat" ? $("repeat-payment-btn") : $("create-payment-btn");
  setBusy(button, true);
  try {
    const payload = {
      order_id: $("payment-order-id").value || crypto.randomUUID(),
      amount: Number($("payment-amount").value),
      currency: $("payment-currency").value || "USD",
    };
    if (!$("idempotency-key").value) newIdempotencyKey();
    const result = await requestJson(`${API.payments}/payments`, {
      method: "POST",
      headers: { "Idempotency-Key": $("idempotency-key").value },
      body: JSON.stringify(payload),
    });
    state.lastPayment = result;
    $(targetOutputId).textContent = formatJson(result);
    showToast(`Платеж: ${result.status}, id ${result.id}`);
  } catch (error) {
    $(targetOutputId).textContent = formatJson(error.body || { error: error.message });
    showToast(`Платеж: ${error.message}`);
  } finally {
    setBusy(button, false);
  }
}

function renderAnalytics(summary) {
  const metrics = [
    ["Всего заказов", summary.total_orders],
    ["Всего платежей", summary.total_payments],
    ["Успешных платежей", summary.successful_payments],
    ["Общая сумма", summary.total_amount],
    ["conversion_rate", summary.conversion_rate],
  ];
  $("analytics-cards").innerHTML = metrics
    .map(([label, value]) => `<article class="metric-card"><h3>${label}</h3><strong>${value}</strong></article>`)
    .join("");

  const bars = [
    ["total_orders", summary.total_orders],
    ["total_payments", summary.total_payments],
    ["successful_payments", summary.successful_payments],
  ];
  const max = Math.max(...bars.map(([, value]) => Number(value) || 0), 1);
  $("analytics-chart").innerHTML = bars
    .map(([label, value]) => {
      const width = Math.max(4, (Number(value) / max) * 100);
      return `
        <div class="bar-row">
          <strong>${label}</strong>
          <div class="bar-track"><div class="bar-fill" style="width: ${width}%"></div></div>
          <span>${value}</span>
        </div>
      `;
    })
    .join("");
}

async function loadAnalytics() {
  const button = $("load-analytics-btn");
  setBusy(button, true);
  try {
    const summary = await requestJson(`${API.analytics}/analytics/summary`);
    renderAnalytics(summary);
    showToast("Аналитика загружена");
  } catch (error) {
    $("analytics-cards").innerHTML = `<article class="metric-card"><h3>Analytics</h3><strong>недоступна</strong></article>`;
    $("analytics-chart").innerHTML = "";
    showToast(`Аналитика: ${error.message}`);
  } finally {
    setBusy(button, false);
  }
}

function bindEvents() {
  $("check-all-services").addEventListener("click", checkAllServices);
  $("register-btn").addEventListener("click", registerUser);
  $("login-btn").addEventListener("click", loginUser);
  $("profile-btn").addEventListener("click", loadProfile);
  $("logout-btn").addEventListener("click", logoutUser);
  $("create-order-btn").addEventListener("click", createOrder);
  $("refresh-order-btn").addEventListener("click", refreshLatestOrder);
  $("load-orders-btn").addEventListener("click", loadOrders);
  $("new-idem-key-btn").addEventListener("click", newIdempotencyKey);
  $("create-payment-btn").addEventListener("click", () => createPayment("payment-output-first"));
  $("repeat-payment-btn").addEventListener("click", () => createPayment("payment-output-repeat"));
  $("load-analytics-btn").addEventListener("click", loadAnalytics);
  document.querySelectorAll("[data-check-service]").forEach((button) => {
    button.addEventListener("click", () => checkService(services.find((item) => item.key === button.dataset.checkService)));
  });
  document.querySelectorAll("[data-stop-service]").forEach((button) => {
    button.addEventListener("click", () => controlService(button.dataset.stopService, "stop"));
  });
  document.querySelectorAll("[data-start-service]").forEach((button) => {
    button.addEventListener("click", () => controlService(button.dataset.startService, "start"));
  });
}

function init() {
  $("email").value = state.email || `demo-${Date.now()}@example.com`;
  $("password").value = "secret123";
  renderServicesSkeleton();
  updateAuthView();
  newIdempotencyKey();
  bindEvents();
  checkAllServices();
  renderAnalytics({
    total_orders: 0,
    total_payments: 0,
    successful_payments: 0,
    total_amount: 0,
    conversion_rate: 0,
  });
}

init();
