import { api } from "./api.js";

const LAST_ORDER_KEY = "campusbite_last_order_number";
const POLL_INTERVAL_MS = 5000;
const STATUS_FLOW = ["Pending", "Preparing", "Ready", "Completed"];

const bannerEl = document.getElementById("canteen-banner");
const alertEl = document.getElementById("alert-box");
const menuEl = document.getElementById("menu-container");
const cartItemsEl = document.getElementById("cart-items");
const cartTotalEl = document.getElementById("cart-total");
const checkoutForm = document.getElementById("checkout-form");
const customerNameInput = document.getElementById("customer-name");
const placeOrderBtn = document.getElementById("place-order-btn");
const trackForm = document.getElementById("track-form");
const trackInput = document.getElementById("track-input");
const trackerResultEl = document.getElementById("tracker-result");

let menuItems = [];
let canteenOpen = false;
const cart = new Map(); // menu_item_id -> quantity
let pollTimer = null;
let notifiedReadyOrder = "";

function formatPrice(value) {
  return `₹${Number(value).toFixed(2)}`;
}

function showAlert(message, type = "error") {
  alertEl.textContent = message;
  alertEl.className = `alert ${type}`;
}

function clearAlert() {
  alertEl.textContent = "";
  alertEl.className = "alert hidden";
}

function escapeHtml(text) {
  const div = document.createElement("div");
  div.textContent = text;
  return div.innerHTML;
}

async function loadCanteenStatus() {
  try {
    const status = await api.getCanteenStatus();
    canteenOpen = status.is_currently_open;
    bannerEl.className = `banner ${canteenOpen ? "open" : "closed"}`;
    const stateText = canteenOpen ? "Canteen is OPEN" : "Canteen is CLOSED";
    const reason = status.is_manually_closed ? " (Temporarily closed)" : "";
    bannerEl.innerHTML = `
      <span>${escapeHtml(stateText + reason)}</span>
      <span>Hours: ${escapeHtml(status.opening_time)} – ${escapeHtml(status.closing_time)}</span>
    `;
  } catch (err) {
    bannerEl.className = "banner closed";
    bannerEl.textContent = err.message;
    canteenOpen = false;
  }
  updateCheckoutButton();
}

async function loadMenu() {
  try {
    menuItems = await api.getMenu();
    syncCartWithStock();
    renderMenu();
    renderCart();
  } catch (err) {
    menuEl.textContent = err.message;
  }
}

function syncCartWithStock() {
  const byId = new Map(menuItems.map((item) => [item.id, item]));
  for (const [itemId, qty] of cart.entries()) {
    const item = byId.get(itemId);
    if (!item || !item.is_available || item.stock_quantity <= 0) {
      cart.delete(itemId);
    } else if (qty > item.stock_quantity) {
      cart.set(itemId, item.stock_quantity);
    }
  }
}

function renderMenu() {
  if (menuItems.length === 0) {
    menuEl.innerHTML = `<p class="muted">No menu items available yet.</p>`;
    return;
  }

  const grouped = new Map();
  for (const item of menuItems) {
    if (!grouped.has(item.category)) {
      grouped.set(item.category, []);
    }
    grouped.get(item.category).push(item);
  }

  const sections = [];
  for (const [category, items] of grouped.entries()) {
    const cardsHtml = items
      .map((item) => {
        const inCart = cart.get(item.id) || 0;
        const canOrder = item.is_available && item.stock_quantity > 0;
        const stockLabel = !item.is_available
          ? "Unavailable"
          : item.stock_quantity > 0
            ? `In stock: ${item.stock_quantity}`
            : "Out of stock";

        const actionHtml = !canOrder
          ? `<button class="btn btn-secondary" disabled>${escapeHtml(stockLabel)}</button>`
          : inCart > 0
            ? `
              <div class="qty-controls">
                <button class="btn btn-secondary btn-sm" data-action="dec" data-id="${item.id}">-</button>
                <span>${inCart}</span>
                <button class="btn btn-secondary btn-sm" data-action="inc" data-id="${item.id}" ${
                  inCart >= item.stock_quantity ? "disabled" : ""
                }>+</button>
              </div>
            `
            : `<button class="btn btn-sm" data-action="add" data-id="${item.id}">Add to Cart</button>`;

        return `
          <div class="menu-item ${canOrder ? "" : "unavailable"}">
            <div>
              <div class="item-name">${escapeHtml(item.name)}</div>
              <div class="item-price">${formatPrice(item.price)}</div>
              <div class="muted">${escapeHtml(stockLabel)}</div>
            </div>
            <div>${actionHtml}</div>
          </div>
        `;
      })
      .join("");

    sections.push(`
      <h3 class="category-title">${escapeHtml(category)}</h3>
      <div class="menu-grid">${cardsHtml}</div>
    `);
  }

  menuEl.innerHTML = sections.join("");
}

function updateCheckoutButton() {
  placeOrderBtn.disabled = cart.size === 0 || !canteenOpen;
}

function renderCart() {
  if (cart.size === 0) {
    cartItemsEl.innerHTML = `<p class="muted">Your cart is empty.</p>`;
    cartTotalEl.textContent = formatPrice(0);
    updateCheckoutButton();
    return;
  }

  const byId = new Map(menuItems.map((item) => [item.id, item]));
  let total = 0;
  const rows = [];

  for (const [itemId, qty] of cart.entries()) {
    const item = byId.get(itemId);
    if (!item) continue;
    const lineTotal = Number(item.price) * qty;
    total += lineTotal;

    rows.push(`
      <div class="cart-line">
        <div>
          <div><strong>${escapeHtml(item.name)}</strong></div>
          <div class="muted">${formatPrice(item.price)} × ${qty} = ${formatPrice(lineTotal)}</div>
        </div>
        <div class="qty-controls">
          <button class="btn btn-secondary btn-sm" data-action="dec" data-id="${item.id}">-</button>
          <button class="btn btn-secondary btn-sm" data-action="inc" data-id="${item.id}" ${
            qty >= item.stock_quantity ? "disabled" : ""
          }>+</button>
        </div>
      </div>
    `);
  }

  cartItemsEl.innerHTML = rows.join("");
  cartTotalEl.textContent = formatPrice(total);
  updateCheckoutButton();
}

function adjustCart(itemId, delta) {
  const item = menuItems.find((m) => m.id === itemId);
  if (!item || !item.is_available) return;

  const current = cart.get(itemId) || 0;
  const next = Math.max(0, Math.min(item.stock_quantity, current + delta));
  if (next === 0) {
    cart.delete(itemId);
  } else {
    cart.set(itemId, next);
  }
  renderMenu();
  renderCart();
}

menuEl.addEventListener("click", (event) => {
  const btn = event.target.closest("button[data-action]");
  if (!btn) return;
  const itemId = Number(btn.dataset.id);
  const action = btn.dataset.action;
  adjustCart(itemId, action === "dec" ? -1 : 1);
});

cartItemsEl.addEventListener("click", (event) => {
  const btn = event.target.closest("button[data-action]");
  if (!btn) return;
  const itemId = Number(btn.dataset.id);
  const action = btn.dataset.action;
  adjustCart(itemId, action === "dec" ? -1 : 1);
});

checkoutForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  clearAlert();

  const customerName = customerNameInput.value.trim();
  if (!customerName || cart.size === 0) return;

  if ("Notification" in window && Notification.permission === "default") {
    Notification.requestPermission().catch(() => {});
  }

  placeOrderBtn.disabled = true;
  try {
    const payload = {
      customer_name: customerName,
      items: Array.from(cart.entries()).map(([menu_item_id, quantity]) => ({
        menu_item_id,
        quantity,
      })),
    };
    const order = await api.createOrder(payload);
    cart.clear();
    customerNameInput.value = "";
    localStorage.setItem(LAST_ORDER_KEY, order.order_number);
    trackInput.value = order.order_number;

    showAlert(`Order placed! Your order number is ${order.order_number}.`, "success");
    await loadMenu();
    startTracking(order.order_number);
  } catch (err) {
    showAlert(err.message, "error");
    await loadMenu();
  } finally {
    updateCheckoutButton();
  }
});

function renderTrackedOrder(order) {
  const currentIdx = STATUS_FLOW.indexOf(order.status);
  const stepsHtml = STATUS_FLOW.map((step, idx) => {
    const cls = idx < currentIdx ? "done" : idx === currentIdx ? "current" : "";
    return `<div class="status-step ${cls}">${escapeHtml(step)}</div>`;
  }).join("");

  const itemsHtml = order.items
    .map(
      (line) =>
        `<li>${escapeHtml(line.item_name_snapshot)} × ${line.quantity} (${formatPrice(
          line.line_total
        )})</li>`
    )
    .join("");

  trackerResultEl.innerHTML = `
    <div><strong>Order:</strong> ${escapeHtml(order.order_number)}</div>
    <div class="muted">Customer: ${escapeHtml(order.customer_name)}</div>
    <div class="status-steps">${stepsHtml}</div>
    <ul style="margin: 0.4rem 0; padding-left: 1.1rem">${itemsHtml}</ul>
    <div><strong>Total:</strong> ${formatPrice(order.total_amount)} (${escapeHtml(
      order.payment_status
    )})</div>
  `;
}

function playReadySound() {
  const AudioCtx = window.AudioContext || window.webkitAudioContext;
  if (!AudioCtx) return;
  try {
    const ctx = new AudioCtx();
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    osc.type = "sine";
    osc.frequency.setValueAtTime(880, ctx.currentTime);
    gain.gain.setValueAtTime(0.15, ctx.currentTime);
    gain.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + 0.4);
    osc.connect(gain);
    gain.connect(ctx.destination);
    osc.start();
    osc.stop(ctx.currentTime + 0.4);
  } catch {
    // Ignore audio autoplay restrictions if browser blocks sound.
  }
}

function notifyOrderReady(order) {
  if (notifiedReadyOrder === order.order_number) return;
  notifiedReadyOrder = order.order_number;

  playReadySound();
  const message = `Order ${order.order_number} is Ready for pickup!`;

  if ("Notification" in window && Notification.permission === "granted") {
    new Notification("CampusBite — Order Ready", { body: message });
  } else {
    showAlert(message, "success");
  }
}

async function fetchTrackedOrder(orderNumber) {
  try {
    const order = await api.getOrder(orderNumber);
    renderTrackedOrder(order);
    if (order.status === "Ready") {
      notifyOrderReady(order);
    }
    if (order.status === "Completed" && pollTimer) {
      clearInterval(pollTimer);
      pollTimer = null;
    }
  } catch (err) {
    trackerResultEl.innerHTML = `<span class="muted">${escapeHtml(err.message)}</span>`;
    if (pollTimer) {
      clearInterval(pollTimer);
      pollTimer = null;
    }
  }
}

function startTracking(orderNumber) {
  if (pollTimer) {
    clearInterval(pollTimer);
    pollTimer = null;
  }
  if (!orderNumber) return;

  if (notifiedReadyOrder !== orderNumber) {
    notifiedReadyOrder = "";
  }
  localStorage.setItem(LAST_ORDER_KEY, orderNumber);
  fetchTrackedOrder(orderNumber);
  pollTimer = setInterval(() => fetchTrackedOrder(orderNumber), POLL_INTERVAL_MS);
}

trackForm.addEventListener("submit", (event) => {
  event.preventDefault();
  const orderNumber = trackInput.value.trim();
  if (orderNumber) {
    startTracking(orderNumber);
  }
});

async function init() {
  await Promise.all([loadCanteenStatus(), loadMenu()]);
  const savedOrder = localStorage.getItem(LAST_ORDER_KEY);
  if (savedOrder) {
    trackInput.value = savedOrder;
    startTracking(savedOrder);
  }
}

init();
