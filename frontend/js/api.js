import { API_BASE_URL } from "./config.js";

export class ApiError extends Error {
  constructor(status, code, message) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
  }
}

async function request(path, options = {}) {
  const { headers = {}, ...rest } = options;

  let response;
  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      ...rest,
      headers: {
        "Content-Type": "application/json",
        ...headers,
      },
    });
  } catch {
    throw new ApiError(0, "NETWORK_ERROR", "Cannot reach CampusBite server. Is the backend running?");
  }

  let data = null;
  const contentType = response.headers.get("content-type") || "";
  if (contentType.includes("application/json")) {
    data = await response.json();
  }

  if (!response.ok) {
    const code = data?.error?.code || "HTTP_ERROR";
    const message = data?.error?.message || `Request failed (${response.status})`;
    throw new ApiError(response.status, code, message);
  }

  return data;
}

export const api = {
  getCanteenStatus() {
    return request("/canteen/status");
  },
  getMenu() {
    return request("/menu");
  },
  createOrder(payload) {
    return request("/orders", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },
  getOrder(orderNumber) {
    return request(`/orders/${encodeURIComponent(orderNumber)}`);
  },
  getOperatorOrders(operatorKey, status = "") {
    const query = status ? `?status=${encodeURIComponent(status)}` : "";
    return request(`/operator/orders${query}`, {
      headers: { "X-Operator-Key": operatorKey },
    });
  },
  updateOrderStatus(operatorKey, orderId, status) {
    return request(`/operator/orders/${orderId}/status`, {
      method: "PATCH",
      headers: { "X-Operator-Key": operatorKey },
      body: JSON.stringify({ status }),
    });
  },
  updateInventory(operatorKey, itemId, payload) {
    return request(`/operator/menu/${itemId}/inventory`, {
      method: "PATCH",
      headers: { "X-Operator-Key": operatorKey },
      body: JSON.stringify(payload),
    });
  },
  updateCanteenHours(operatorKey, payload) {
    return request("/operator/canteen/hours", {
      method: "PUT",
      headers: { "X-Operator-Key": operatorKey },
      body: JSON.stringify(payload),
    });
  },
};
