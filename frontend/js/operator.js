import { ApiError, api } from "./api.js";

const OPERATOR_KEY_STORAGE = "campusbite_operator_key";
const POLL_INTERVAL_MS = 5000;
const NEXT_STATUS = {
  Pending: "Preparing",
  Preparing: "Ready",
  Ready: "Completed",
};

const alertEl = document.getElementById("alert-box");
const authSection = document.getElementById("auth-section");
const authForm = document.getElementById("auth-form");
const keyInput = document.getElementById("operator-key-input");
const dashboardSection = document.getElementById("dashboard-section");
const lockBtn = document.getElementById("lock-btn");
const statusFiltersEl = document.getElementById("status-filters");
const ordersEl = document.getElementById("orders-container");
const inventoryBody = document.getElementById("inventory-tbody");
const hoursForm = document.getElementById("hours-form");
const openingTimeInput = document.getElementById("opening-time-input");
const closingTimeInput = document.getElementById("closing-time-input");
const manualCloseCheckbox = document.getElementById("manual-close-checkbox");

let operatorKey = sessionStorage.getItem(OPERATOR_KEY_STORAGE) || "";
let activeStatusFilter = "";
let pollTimer = null;

function formatPrice(value) {
  return `₹${Number(value).toFixed(2)}`;
}

function escapeHtml(text) {
  const div = document.createElement("div");
  div.textContent = text;
  return div.innerHTML;
}

function showAlert(message, type = "error") {
  alertEl.textContent = message;
  alertEl.className = `alert ${type}`;
}

function clearAlert() {
  alertEl.textContent = "";
  alertEl.className = "alert hidden";
}

function stopPolling() {
  if (pollTimer) {
    clearInterval(pollTimer);
    pollTimer = null;
  }
}

function lockDashboard(message = "") {
  stopPolling();
  operatorKey = "";
  sessionStorage.removeItem(OPERATOR_KEY_STORAGE);
  dashboardSection.classList.add("hidden");
  lockBtn.classList.add("hidden");
  authSection.classList.remove("hidden");
  if (message) {
    showAlert(message, "error");
  }
}

function handleApiError(err) {
  if (err instanceof ApiError && err.status === 401) {
    lockDashboard("Invalid operator key. Please enter it again.");
    return;
  }
  showAlert(err.message, "error");
}

function renderOrders(orders) {
  if (orders.length === 0) {
    ordersEl.innerHTML = `<p class="muted">No orders found.</p>`;
    return;
  }

  ordersEl.innerHTML = orders
    .map((order) => {
      const nextStatus = NEXT_STATUS[order.status];
      const itemsHtml = order.items
        .map(
          (line) =>
            `<li>${escapeHtml(line.item_name_snapshot)} × ${line.quantity} (${formatPrice(
              line.line_total
            )})</li>`
        )
        .join("");

      const actionHtml = nextStatus
        ? `<button class="btn btn-sm" data-order-id="${order.id}" data-next-status="${nextStatus}">
             Mark ${escapeHtml(nextStatus)}
           </button>`
        : `<span class="muted">Done</span>`;

      return `
        <div class="card" style="margin-bottom: 0">
          <div class="order-card-header">
            <div>
              <strong>${escapeHtml(order.order_number)}</strong>
              <span class="muted"> — ${escapeHtml(order.customer_name)}</span>
            </div>
            <span class="badge badge-${escapeHtml(order.status)}">${escapeHtml(order.status)}</span>
          </div>
          <ul style="margin: 0.35rem 0 0.65rem; padding-left: 1.15rem">${itemsHtml}</ul>
          <div class="order-card-header" style="margin-bottom: 0">
            <strong>Total: ${formatPrice(order.total_amount)}</strong>
            ${actionHtml}
          </div>
        </div>
      `;
    })
    .join("");
}

async function loadOrders() {
  if (!operatorKey) return false;
  try {
    const orders = await api.getOperatorOrders(operatorKey, activeStatusFilter);
    renderOrders(orders);
    return true;
  } catch (err) {
    handleApiError(err);
    return false;
  }
}

function renderInventory(items) {
  if (items.length === 0) {
    inventoryBody.innerHTML = `<tr><td colspan="6" class="muted">No menu items found.</td></tr>`;
    return;
  }

  inventoryBody.innerHTML = items
    .map(
      (item) => `
      <tr data-item-id="${item.id}">
        <td><strong>${escapeHtml(item.name)}</strong></td>
        <td>${escapeHtml(item.category)}</td>
        <td>${formatPrice(item.price)}</td>
        <td>
          <input
            class="stock-input"
            type="number"
            min="0"
            value="${item.stock_quantity}"
            aria-label="Stock for ${escapeHtml(item.name)}"
          />
        </td>
        <td>
          <input
            type="checkbox"
            class="avail-checkbox"
            ${item.is_available ? "checked" : ""}
            aria-label="Available for ${escapeHtml(item.name)}"
          />
        </td>
        <td>
          <button class="btn btn-secondary btn-sm save-inv-btn" type="button">Save</button>
        </td>
      </tr>
    `
    )
    .join("");
}

async function loadInventory() {
  try {
    const items = await api.getMenu();
    renderInventory(items);
  } catch (err) {
    showAlert(err.message, "error");
  }
}

async function loadCanteenHours() {
  try {
    const status = await api.getCanteenStatus();
    openingTimeInput.value = status.opening_time;
    closingTimeInput.value = status.closing_time;
    manualCloseCheckbox.checked = Boolean(status.is_manually_closed);
  } catch (err) {
    showAlert(err.message, "error");
  }
}

async function unlockDashboard() {
  clearAlert();
  const ok = await loadOrders();
  if (!ok) return;

  authSection.classList.add("hidden");
  dashboardSection.classList.remove("hidden");
  lockBtn.classList.remove("hidden");

  await Promise.all([loadInventory(), loadCanteenHours()]);
  stopPolling();
  pollTimer = setInterval(loadOrders, POLL_INTERVAL_MS);
}

authForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const entered = keyInput.value.trim();
  if (!entered) return;

  operatorKey = entered;
  sessionStorage.setItem(OPERATOR_KEY_STORAGE, entered);
  keyInput.value = "";
  await unlockDashboard();
});

lockBtn.addEventListener("click", () => {
  clearAlert();
  lockDashboard();
});

statusFiltersEl.addEventListener("click", async (event) => {
  const btn = event.target.closest("button[data-status]");
  if (!btn) return;

  activeStatusFilter = btn.dataset.status;
  for (const child of statusFiltersEl.querySelectorAll("button")) {
    child.className =
      child === btn ? "btn btn-sm" : "btn btn-secondary btn-sm";
  }
  await loadOrders();
});

ordersEl.addEventListener("click", async (event) => {
  const btn = event.target.closest("button[data-order-id]");
  if (!btn) return;

  clearAlert();
  btn.disabled = true;
  const orderId = Number(btn.dataset.orderId);
  const nextStatus = btn.dataset.nextStatus;

  try {
    await api.updateOrderStatus(operatorKey, orderId, nextStatus);
    await Promise.all([loadOrders(), loadInventory()]);
  } catch (err) {
    handleApiError(err);
    btn.disabled = false;
  }
});

inventoryBody.addEventListener("click", async (event) => {
  const btn = event.target.closest(".save-inv-btn");
  if (!btn) return;

  clearAlert();
  const row = btn.closest("tr[data-item-id]");
  const itemId = Number(row.dataset.itemId);
  const stockValue = Number(row.querySelector(".stock-input").value);
  const isAvailable = row.querySelector(".avail-checkbox").checked;

  if (!Number.isInteger(stockValue) || stockValue < 0) {
    showAlert("Stock quantity must be a non-negative whole number.", "error");
    return;
  }

  btn.disabled = true;
  try {
    await api.updateInventory(operatorKey, itemId, {
      stock_quantity: stockValue,
      is_available: isAvailable,
    });
    showAlert("Inventory updated.", "success");
    await loadInventory();
  } catch (err) {
    handleApiError(err);
  } finally {
    btn.disabled = false;
  }
});

hoursForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  clearAlert();
  try {
    const updated = await api.updateCanteenHours(operatorKey, {
      opening_time: openingTimeInput.value,
      closing_time: closingTimeInput.value,
      is_manually_closed: manualCloseCheckbox.checked,
    });
    const stateLabel = updated.is_currently_open ? "OPEN" : "CLOSED";
    showAlert(`Canteen hours saved (${updated.opening_time} – ${updated.closing_time}, currently ${stateLabel}).`, "success");
  } catch (err) {
    handleApiError(err);
  }
});

if (operatorKey) {
  unlockDashboard();
}
