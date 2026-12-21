export interface UserProfile {
  id: string;
  email?: string | null;
  name: string;
  diet: "veg" | "eggetarian" | "nonveg" | "jain";
  allergens: string[];
  city: string;
  budget?: number | null;
}

export interface Restaurant {
  id: string;
  name: string;
  city: string;
  cuisine: string;
  description: string;
  lat: number;
  lng: number;
  rating: number;
  open_hours: string;
  is_open: boolean;
  price_band: number;
  estimated_delivery_minutes?: number | null;
}

export interface Dish {
  id: string;
  restaurant_id: string;
  name: string;
  veg_type: "veg" | "egg" | "nonveg";
  jain_friendly: boolean;
  spice_level: number;
  allergens: string[] | null;
  price: number;
  prep_minutes: number;
  rating: number;
  is_available: boolean;
}

export interface CartItem {
  dish_id: string;
  dish_name: string;
  restaurant_id: string;
  restaurant_name: string;
  veg_type: string;
  jain_friendly: boolean;
  allergens: string[] | null;
  unit_price: number;
  quantity: number;
  line_total: number;
}

export interface Cart {
  restaurant_id: string | null;
  restaurant_name: string | null;
  items: CartItem[];
  total_items: number;
  total_amount: number;
  estimated_eta_minutes: number | null;
}

export interface OrderPreview {
  confirmation_id: string;
  restaurant_id: string;
  restaurant_name: string;
  items: CartItem[];
  total_amount: number;
  estimated_eta_minutes: number;
  expires_at: string;
  requires_high_value_confirm: boolean;
  requires_budget_confirm?: boolean;
  within_budget: boolean;
  budget_warning?: string | null;
}

export interface OrderItem {
  dish_id: string;
  dish_name: string;
  quantity: number;
  unit_price: number;
  line_total: number;
}

export interface Order {
  id: string;
  restaurant_id: string;
  restaurant_name: string;
  confirmation_id: string;
  status: "PLACED" | "ACCEPTED" | "PREPARING" | "OUT_FOR_DELIVERY" | "DELIVERED" | "CANCELLED";
  total_amount: number;
  eta_minutes: number;
  delivery_city: string;
  items: OrderItem[];
  status_history: { status: string; timestamp: string }[];
  created_at: string;
}

export interface ToolCallRecord {
  tool: string;
  arguments: Record<string, unknown>;
  result: unknown;
  error?: string | null;
}

export interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  tool_calls?: ToolCallRecord[];
  provider?: string;
}
