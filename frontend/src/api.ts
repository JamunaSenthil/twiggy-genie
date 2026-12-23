import { Cart, Dish, Order, OrderPreview, Restaurant, ToolCallRecord, UserProfile } from "./types";

const API_BASE = (import.meta.env.VITE_API_BASE_URL || "").replace(/\/$/, "");

function authHeaders(token: string | null): Record<string, string> {
  const h: Record<string, string> = { "Content-Type": "application/json" };
  if (token) h["Authorization"] = `Bearer ${token}`;
  return h;
}

async function handleJson<T>(res: Response): Promise<T> {
  if (!res.ok) {
    let msg = `Request failed (${res.status})`;
    try {
      const err = await res.json();
      msg = err.detail || err.error || msg;
    } catch {
      // ignore
    }
    throw new Error(msg);
  }
  return res.json();
}

export const api = {
  async getHealth(): Promise<{ status: string; ai_provider: string }> {
    const res = await fetch(`${API_BASE}/health`);
    return handleJson(res);
  },

  async signup(payload: {
    email: string;
    password: string;
    name: string;
    diet: string;
    allergens: string[];
    city: string;
    budget?: number | null;
  }): Promise<{ token: string; user: UserProfile }> {
    const res = await fetch(`${API_BASE}/api/auth/signup`, {
      method: "POST",
      headers: authHeaders(null),
      body: JSON.stringify(payload),
    });
    return handleJson(res);
  },

  async login(email: string, password: string): Promise<{ token: string; user: UserProfile }> {
    const res = await fetch(`${API_BASE}/api/auth/login`, {
      method: "POST",
      headers: authHeaders(null),
      body: JSON.stringify({ email, password }),
    });
    return handleJson(res);
  },

  async createGuestToken(payload: {
    diet: string;
    allergens: string[];
    city: string;
    budget?: number | null;
  }): Promise<{ token: string }> {
    const res = await fetch(`${API_BASE}/api/eval/token`, {
      method: "POST",
      headers: authHeaders(null),
      body: JSON.stringify(payload),
    });
    return handleJson(res);
  },

  async getMe(token: string): Promise<UserProfile> {
    const res = await fetch(`${API_BASE}/api/auth/me`, { headers: authHeaders(token) });
    return handleJson(res);
  },

  async updateProfile(token: string, payload: Partial<UserProfile>): Promise<UserProfile> {
    const res = await fetch(`${API_BASE}/api/auth/profile`, {
      method: "PUT",
      headers: authHeaders(token),
      body: JSON.stringify(payload),
    });
    return handleJson(res);
  },

  async searchRestaurants(
    token: string,
    params: {
      city?: string;
      cuisine?: string;
      veg_only?: boolean;
      max_eta_minutes?: number;
      min_rating?: number;
      query?: string;
      include_closed?: boolean;
    }
  ): Promise<Restaurant[]> {
    const qs = new URLSearchParams();
    if (params.city) qs.set("city", params.city);
    if (params.cuisine) qs.set("cuisine", params.cuisine);
    if (params.veg_only) qs.set("veg_only", "true");
    if (params.max_eta_minutes) qs.set("max_eta_minutes", String(params.max_eta_minutes));
    if (params.min_rating) qs.set("min_rating", String(params.min_rating));
    if (params.query) qs.set("query", params.query);
    if (params.include_closed) qs.set("include_closed", "true");
    const res = await fetch(`${API_BASE}/api/restaurants?${qs.toString()}`, {
      headers: authHeaders(token),
    });
    return handleJson(res);
  },

  async getMenu(
    token: string,
    restaurantId: string,
    safeOnly = false
  ): Promise<{ restaurant: Restaurant; dishes: Dish[] }> {
    const res = await fetch(
      `${API_BASE}/api/restaurants/${restaurantId}/menu?safe_only=${safeOnly}`,
      { headers: authHeaders(token) }
    );
    return handleJson(res);
  },

  async getCart(token: string): Promise<Cart> {
    const res = await fetch(`${API_BASE}/api/cart`, { headers: authHeaders(token) });
    return handleJson(res);
  },

  async addToCart(
    token: string,
    dishId: string,
    quantity = 1,
    replaceCart = false
  ): Promise<Cart> {
    const res = await fetch(`${API_BASE}/api/cart/items?replace_cart=${replaceCart}`, {
      method: "POST",
      headers: authHeaders(token),
      body: JSON.stringify({ dish_id: dishId, quantity }),
    });
    return handleJson(res);
  },

  async updateCartItem(token: string, dishId: string, quantity: number): Promise<Cart> {
    const res = await fetch(`${API_BASE}/api/cart/items/${dishId}`, {
      method: "PUT",
      headers: authHeaders(token),
      body: JSON.stringify({ quantity }),
    });
    return handleJson(res);
  },

  async clearCart(token: string): Promise<Cart> {
    const res = await fetch(`${API_BASE}/api/cart`, {
      method: "DELETE",
      headers: authHeaders(token),
    });
    return handleJson(res);
  },

  async previewOrder(token: string): Promise<OrderPreview> {
    const res = await fetch(`${API_BASE}/api/orders/preview`, {
      method: "POST",
      headers: authHeaders(token),
    });
    return handleJson(res);
  },

  async placeOrder(
    token: string,
    confirmationId: string,
    confirmHighValue = false,
    confirmOverBudget = false
  ): Promise<Order> {
    const res = await fetch(`${API_BASE}/api/orders`, {
      method: "POST",
      headers: authHeaders(token),
      body: JSON.stringify({
        confirmation_id: confirmationId,
        confirm_high_value: confirmHighValue,
        confirm_over_budget: confirmOverBudget,
      }),
    });
    return handleJson(res);
  },

  async listOrders(token: string): Promise<Order[]> {
    const res = await fetch(`${API_BASE}/api/orders`, { headers: authHeaders(token) });
    return handleJson(res);
  },

  async trackOrder(token: string, orderId: string): Promise<Order> {
    const res = await fetch(`${API_BASE}/api/orders/${orderId}`, { headers: authHeaders(token) });
    return handleJson(res);
  },

  async cancelOrder(token: string, orderId: string): Promise<Order> {
    const res = await fetch(`${API_BASE}/api/orders/${orderId}/cancel`, {
      method: "POST",
      headers: authHeaders(token),
    });
    return handleJson(res);
  },

  async streamChat(
    token: string,
    message: string,
    sessionId: string,
    onToolCall: (tc: ToolCallRecord) => void,
    onToken: (text: string) => void,
    onDone: (payload: { reply: string; tool_calls: ToolCallRecord[]; provider: string }) => void
  ): Promise<void> {
    const res = await fetch(`${API_BASE}/api/agent/chat/stream`, {
      method: "POST",
      headers: authHeaders(token),
      body: JSON.stringify({ message, session_id: sessionId }),
    });
    if (!res.ok || !res.body) {
      throw new Error(`Chat failed (${res.status})`);
    }
    const reader = res.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";
    let currentEvent = "";

    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      const lines = buffer.split("\n");
      buffer = lines.pop() || "";

      for (const line of lines) {
        if (line.startsWith("event:")) {
          currentEvent = line.slice(6).trim();
        } else if (line.startsWith("data:")) {
          const raw = line.slice(5).trim();
          if (!raw) continue;
          const parsed = JSON.parse(raw);
          if (currentEvent === "tool_call") onToolCall(parsed);
          else if (currentEvent === "token") onToken(parsed.text);
          else if (currentEvent === "done") onDone(parsed);
        }
      }
    }
  },
};
