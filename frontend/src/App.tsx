import React, { useCallback, useEffect, useState } from "react";
import {
  AlertTriangle,
  ArrowLeft,
  ArrowRight,
  Bot,
  Check,
  Clock,
  Flame,
  Home,
  LogOut,
  MapPin,
  Menu,
  Minus,
  Package,
  Plus,
  Search,
  ShoppingBag,
  Sparkles,
  Star,
  Store,
  Tag,
  Trash2,
  User as UserIcon,
  UtensilsCrossed,
  X,
} from "lucide-react";
import { api } from "./api";
import { AuthPanel } from "./components/AuthPanel";
import {
  CUISINE_PHOTOS,
  FoodBanner,
  getDishPhotoById,
  HERO_PHOTOS,
} from "./components/FoodVisual";
import { GenieChat } from "./components/GenieChat";
import { OrderTracker } from "./components/OrderTracker";
import { Cart, Dish, Order, OrderPreview, Restaurant, UserProfile } from "./types";

type NavSection = "home" | "restaurants" | "genie" | "cart" | "orders" | "profile";

const CITIES = ["Bengaluru", "Mumbai", "Delhi", "Hyderabad", "Chennai", "Pune"];
const CUISINES = [
  "South Indian",
  "North Indian",
  "Biryani",
  "Chinese",
  "Street Food",
  "Healthy",
  "Desserts",
  "Seafood",
];
const ALLERGENS = ["peanut", "dairy", "gluten", "shellfish", "tree_nut", "soy", "egg"];
const DIETS: UserProfile["diet"][] = ["veg", "jain", "eggetarian", "nonveg"];

const OFFERS = [
  {
    title: "20% OFF on Safe Combos",
    subtitle: "Verified allergen-free meals under ₹350",
    tag: "GENIE20",
    bg: "from-[#F97316] to-amber-500",
  },
  {
    title: "Express 25-Min Delivery",
    subtitle: "Top-rated kitchens near you",
    tag: "FAST25",
    bg: "from-[#172033] to-slate-800",
  },
  {
    title: "Jain & Veg Specials",
    subtitle: "100% backend-verified dietary safety",
    tag: "SAFE100",
    bg: "from-emerald-600 to-teal-600",
  },
];

interface RecommendedDish extends Dish {
  restaurant_name: string;
  cuisine: string;
}

export function App() {
  const [token, setToken] = useState<string | null>(() => localStorage.getItem("tg_token"));
  const [user, setUser] = useState<UserProfile | null>(null);
  const [activeNav, setActiveNav] = useState<NavSection>("home");
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [genieDrawerOpen, setGenieDrawerOpen] = useState(false);

  const [restaurants, setRestaurants] = useState<Restaurant[]>([]);
  const [recommendedDishes, setRecommendedDishes] = useState<RecommendedDish[]>([]);
  const [selectedRestaurant, setSelectedRestaurant] = useState<Restaurant | null>(null);
  const [dishes, setDishes] = useState<Dish[]>([]);
  const [cart, setCart] = useState<Cart>({
    restaurant_id: null,
    restaurant_name: null,
    items: [],
    total_items: 0,
    total_amount: 0,
    estimated_eta_minutes: null,
  });
  const [orders, setOrders] = useState<Order[]>([]);
  const [preview, setPreview] = useState<OrderPreview | null>(null);
  const [highValueConfirm, setHighValueConfirm] = useState(false);
  const [overBudgetConfirm, setOverBudgetConfirm] = useState(false);

  // Filters
  const [cityFilter, setCityFilter] = useState("");
  const [cuisineFilter, setCuisineFilter] = useState("");
  const [vegOnly, setVegOnly] = useState(false);
  const [searchQuery, setSearchQuery] = useState("");
  const [safeMenuOnly, setSafeMenuOnly] = useState(true);

  // Profile form state
  const [profileName, setProfileName] = useState("");
  const [profileCity, setProfileCity] = useState("Bengaluru");
  const [profileDiet, setProfileDiet] = useState<UserProfile["diet"]>("veg");
  const [profileBudget, setProfileBudget] = useState("");
  const [profileAllergens, setProfileAllergens] = useState<string[]>([]);
  const [savingProfile, setSavingProfile] = useState(false);

  const [loadingRestaurants, setLoadingRestaurants] = useState(false);
  const [loadingMenu, setLoadingMenu] = useState(false);
  const [bannerError, setBannerError] = useState<string | null>(null);
  const [bannerSuccess, setBannerSuccess] = useState<string | null>(null);

  const refreshCartAndOrders = useCallback(async () => {
    if (!token) return;
    try {
      const [c, o] = await Promise.all([api.getCart(token), api.listOrders(token)]);
      setCart(c);
      setOrders(o);
    } catch {
      // ignore background refresh errors
    }
  }, [token]);

  const loadPopularDishes = useCallback(
    async (restList: Restaurant[]) => {
      if (!token || restList.length === 0) {
        setRecommendedDishes([]);
        return;
      }
      try {
        const top = restList.slice(0, 6);
        const menus = await Promise.all(top.map((r) => api.getMenu(token, r.id, true)));
        const collected: RecommendedDish[] = [];
        menus.forEach((m, idx) => {
          const rest = top[idx];
          m.dishes.slice(0, 2).forEach((d) => {
            collected.push({
              ...d,
              restaurant_name: rest.name,
              cuisine: rest.cuisine,
            });
          });
        });
        setRecommendedDishes(collected.slice(0, 8));
      } catch {
        setRecommendedDishes([]);
      }
    },
    [token]
  );

  const loadRestaurants = useCallback(
    async (overrideCity?: string, overrideCuisine?: string) => {
      if (!token) return;
      setLoadingRestaurants(true);
      setBannerError(null);
      try {
        const res = await api.searchRestaurants(token, {
          city: overrideCity ?? (cityFilter || user?.city || "Bengaluru"),
          cuisine: (overrideCuisine !== undefined ? overrideCuisine : cuisineFilter) || undefined,
          veg_only: vegOnly || undefined,
          query: searchQuery || undefined,
        });
        setRestaurants(res);
        loadPopularDishes(res);
      } catch (err) {
        setBannerError(err instanceof Error ? err.message : "Failed to load restaurants");
      } finally {
        setLoadingRestaurants(false);
      }
    },
    [token, cityFilter, cuisineFilter, vegOnly, searchQuery, user?.city, loadPopularDishes]
  );

  useEffect(() => {
    if (!token) return;
    api
      .getMe(token)
      .then((u) => {
        setUser(u);
        setCityFilter(u.city);
        setProfileName(u.name);
        setProfileCity(u.city);
        setProfileDiet(u.diet);
        setProfileBudget(u.budget ? String(u.budget) : "");
        setProfileAllergens(u.allergens || []);
        loadRestaurants(u.city);
        refreshCartAndOrders();
      })
      .catch(() => {
        localStorage.removeItem("tg_token");
        setToken(null);
        setUser(null);
      });
  }, [token]);

  const handleOpenMenu = async (r: Restaurant) => {
    if (!token) return;
    setSelectedRestaurant(r);
    setActiveNav("restaurants");
    setLoadingMenu(true);
    setBannerError(null);
    window.scrollTo({ top: 0, behavior: "smooth" });
    try {
      const data = await api.getMenu(token, r.id, safeMenuOnly);
      setDishes(data.dishes);
    } catch (err) {
      setBannerError(err instanceof Error ? err.message : "Failed to load menu");
    } finally {
      setLoadingMenu(false);
    }
  };

  useEffect(() => {
    if (selectedRestaurant && token) {
      handleOpenMenu(selectedRestaurant);
    }
  }, [safeMenuOnly]);

  const handleAddToCart = async (dishId: string, dishName?: string) => {
    if (!token) return;
    setBannerError(null);
    setBannerSuccess(null);
    setPreview(null);
    try {
      const updated = await api.addToCart(token, dishId, 1, false);
      setCart(updated);
      setBannerSuccess(`Added ${dishName || "dish"} to your cart.`);
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Could not add dish";
      if (msg.includes("replace_cart")) {
        if (window.confirm("Your cart has items from another restaurant. Replace cart?")) {
          const updated = await api.addToCart(token, dishId, 1, true);
          setCart(updated);
          setBannerSuccess(`Replaced cart with ${dishName || "dish"}.`);
        }
      } else {
        setBannerError(msg);
      }
    }
  };

  const handleUpdateQty = async (dishId: string, qty: number) => {
    if (!token) return;
    setBannerError(null);
    setPreview(null);
    try {
      const updated = await api.updateCartItem(token, dishId, qty);
      setCart(updated);
    } catch (err) {
      setBannerError(err instanceof Error ? err.message : "Failed to update cart");
    }
  };

  const handlePreviewOrder = async () => {
    if (!token) return;
    setBannerError(null);
    setHighValueConfirm(false);
    setOverBudgetConfirm(false);
    try {
      const p = await api.previewOrder(token);
      setPreview(p);
    } catch (err) {
      setBannerError(err instanceof Error ? err.message : "Failed to preview order");
    }
  };

  const handlePlaceOrder = async () => {
    if (!token || !preview) return;
    setBannerError(null);
    try {
      const placed = await api.placeOrder(
        token,
        preview.confirmation_id,
        highValueConfirm,
        overBudgetConfirm
      );
      setPreview(null);
      await refreshCartAndOrders();
      setBannerSuccess(`Order ${placed.id} placed at ${placed.restaurant_name}!`);
      setActiveNav("orders");
    } catch (err) {
      setBannerError(err instanceof Error ? err.message : "Failed to place order");
    }
  };

  const handleCancelOrder = async (orderId: string) => {
    if (!token) return;
    try {
      await api.cancelOrder(token, orderId);
      await refreshCartAndOrders();
      setBannerSuccess(`Order ${orderId} cancelled.`);
    } catch (err) {
      setBannerError(err instanceof Error ? err.message : "Failed to cancel order");
    }
  };

  const handleSaveProfile = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!token) return;
    setSavingProfile(true);
    setBannerError(null);
    setBannerSuccess(null);
    try {
      const updated = await api.updateProfile(token, {
        name: profileName,
        city: profileCity,
        diet: profileDiet,
        budget: profileBudget.trim() ? Number(profileBudget) : null,
        allergens: profileAllergens,
      });
      setUser(updated);
      setCityFilter(updated.city);
      loadRestaurants(updated.city);
      setBannerSuccess("Profile & dietary guardrails updated.");
    } catch (err) {
      setBannerError(err instanceof Error ? err.message : "Failed to update profile");
    } finally {
      setSavingProfile(false);
    }
  };

  const handleLogout = () => {
    localStorage.removeItem("tg_token");
    setToken(null);
    setUser(null);
  };

  if (!token || !user) {
    return (
      <AuthPanel
        onAuthenticated={(tok, u) => {
          localStorage.setItem("tg_token", tok);
          setToken(tok);
          setUser(u);
          setCityFilter(u.city);
          setActiveNav("home");
        }}
      />
    );
  }

  const navItems: { id: NavSection; label: string; icon: React.ReactNode; badge?: number }[] = [
    { id: "home", label: "Home", icon: <Home className="w-4 h-4" /> },
    { id: "restaurants", label: "Explore", icon: <Store className="w-4 h-4" /> },
    { id: "genie", label: "Genie AI", icon: <Bot className="w-4 h-4" /> },
    { id: "cart", label: "Cart", icon: <ShoppingBag className="w-4 h-4" />, badge: cart.total_items },
    { id: "orders", label: "Orders", icon: <Package className="w-4 h-4" />, badge: orders.length },
    { id: "profile", label: "Profile", icon: <UserIcon className="w-4 h-4" /> },
  ];

  const renderCartCard = () => (
    <div className="bg-white rounded-3xl border border-slate-200 shadow-sm p-6 space-y-4">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2.5">
          <ShoppingBag className="w-5 h-5 text-[#F97316]" />
          <h2 className="font-bold text-[20px] text-[#172033]">Your Cart</h2>
        </div>
        {cart.items.length > 0 && (
          <button
            type="button"
            onClick={() => api.clearCart(token).then(setCart)}
            className="text-[13px] font-semibold text-slate-600 hover:text-red-700 flex items-center gap-1"
          >
            <Trash2 className="w-4 h-4" /> Clear
          </button>
        )}
      </div>

      {cart.items.length === 0 ? (
        <div className="text-[15px] text-slate-600 py-8 text-center bg-[#fffaf5] rounded-2xl border border-dashed border-orange-200">
          Your cart is empty. Browse restaurants or ask Genie AI to build a meal!
        </div>
      ) : (
        <>
          <div className="text-[15px] font-bold text-[#172033] pb-2 border-b border-slate-100">
            {cart.restaurant_name}
          </div>
          <div className="space-y-3">
            {cart.items.map((item) => (
              <div key={item.dish_id} className="flex items-center justify-between gap-3 text-[15px]">
                <img
                  src={getDishPhotoById(item.dish_id)}
                  alt={item.dish_name}
                  loading="lazy"
                  className="h-12 w-12 shrink-0 rounded-xl object-cover"
                />
                <div className="flex-1 pr-2">
                  <div className="font-semibold text-[#172033]">{item.dish_name}</div>
                  <div className="text-[13px] text-slate-600">₹{item.unit_price} each</div>
                </div>
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    aria-label={`Decrease quantity of ${item.dish_name}`}
                    onClick={() => handleUpdateQty(item.dish_id, item.quantity - 1)}
                    className="p-1.5 rounded-lg border border-slate-300 hover:bg-slate-100"
                  >
                    <Minus className="w-3.5 h-3.5" />
                  </button>
                  <span className="w-5 text-center font-bold">{item.quantity}</span>
                  <button
                    type="button"
                    aria-label={`Increase quantity of ${item.dish_name}`}
                    onClick={() => handleUpdateQty(item.dish_id, item.quantity + 1)}
                    className="p-1.5 rounded-lg border border-slate-300 hover:bg-slate-100"
                  >
                    <Plus className="w-3.5 h-3.5" />
                  </button>
                  <span className="w-16 text-right font-bold">₹{item.line_total}</span>
                </div>
              </div>
            ))}
          </div>

          <div className="border-t border-slate-200 pt-3 flex items-center justify-between text-[17px] font-bold text-[#172033]">
            <span>Total (ETA {cart.estimated_eta_minutes} mins)</span>
            <span>₹{cart.total_amount}</span>
          </div>

          {!preview ? (
            <button
              type="button"
              onClick={handlePreviewOrder}
              className="w-full py-3.5 rounded-xl bg-[#172033] hover:bg-slate-800 text-white text-[15px] font-bold shadow-sm transition"
            >
              Preview Order &amp; Generate Confirmation ID
            </button>
          ) : (
            <div className="rounded-2xl bg-orange-50 border border-orange-200 p-4 space-y-3 text-[14px]">
              <div className="font-semibold text-[#172033]">
                Confirmation ID:{" "}
                <code className="bg-white px-2 py-0.5 rounded border border-orange-200 text-[13px] break-all">
                  {preview.confirmation_id}
                </code>
              </div>
              {preview.budget_warning && (
                <label className="flex items-center gap-2 text-amber-900 font-semibold cursor-pointer">
                  <input
                    type="checkbox"
                    checked={overBudgetConfirm}
                    onChange={(e) => setOverBudgetConfirm(e.target.checked)}
                    className="w-4 h-4 accent-[#F97316]"
                  />
                  <span>⚠️ {preview.budget_warning} — Confirm over-budget order</span>
                </label>
              )}
              {preview.requires_high_value_confirm && (
                <label className="flex items-center gap-2 text-red-800 font-semibold cursor-pointer">
                  <input
                    type="checkbox"
                    checked={highValueConfirm}
                    onChange={(e) => setHighValueConfirm(e.target.checked)}
                    className="w-4 h-4 accent-[#F97316]"
                  />
                  Confirm high-value order (&gt; ₹2,000)
                </label>
              )}
              <button
                type="button"
                onClick={handlePlaceOrder}
                disabled={
                  (preview.requires_high_value_confirm && !highValueConfirm) ||
                  (Boolean(preview.requires_budget_confirm) && !overBudgetConfirm)
                }
                className="w-full py-3 rounded-xl bg-emerald-600 hover:bg-emerald-700 text-white font-bold text-[15px] flex items-center justify-center gap-1.5 disabled:opacity-50 transition"
              >
                <Check className="w-4 h-4" /> Confirm &amp; Place Order (₹{preview.total_amount})
              </button>
            </div>
          )}
        </>
      )}
    </div>
  );

  const renderRestaurantGrid = (items: Restaurant[]) => (
    <div className="grid grid-cols-[repeat(auto-fit,minmax(280px,1fr))] gap-6">
      {loadingRestaurants ? (
        <div className="col-span-full text-center py-14 text-[16px] text-slate-600 bg-white rounded-3xl border border-slate-200">
          Discovering top kitchens in {cityFilter || user.city}...
        </div>
      ) : items.length === 0 ? (
        <div className="col-span-full text-center py-14 text-[16px] text-slate-600 bg-white rounded-3xl border border-slate-200">
          No open restaurants matched your filters. Try clearing your search or cuisine filter.
        </div>
      ) : (
        items.map((r) => (
          <button
            key={r.id}
            type="button"
            onClick={() => handleOpenMenu(r)}
            className="text-left bg-white rounded-3xl border border-slate-200/90 overflow-hidden hover:-translate-y-1 hover:shadow-xl hover:border-orange-300 transition-all duration-300 flex flex-col"
          >
            <FoodBanner
              cuisine={r.cuisine}
              restaurantId={r.id}
              aspectClass="aspect-[16/10]"
              badge={`${r.estimated_delivery_minutes ?? 25} mins`}
              bottomLeftBadge={r.cuisine}
            />
            <div className="p-5 space-y-2.5 flex-1 flex flex-col justify-between w-full">
              <div>
                <div className="flex items-start justify-between gap-2">
                  <h3 className="font-bold text-[18px] text-[#172033] leading-snug">{r.name}</h3>
                  <span className="flex items-center gap-1 text-[13px] font-bold bg-emerald-600 text-white px-2.5 py-0.5 rounded-lg shrink-0">
                    <Star className="w-3.5 h-3.5 fill-current" /> {r.rating}
                  </span>
                </div>
                <p className="text-[14px] text-slate-600 line-clamp-2 mt-1">{r.description}</p>
              </div>
              <div className="flex items-center justify-between text-[13px] text-slate-700 pt-3 border-t border-slate-100">
                <span className="font-semibold text-[#172033]">
                  {"₹".repeat(r.price_band)} • {r.city}
                </span>
                <span className={r.is_open ? "text-emerald-700 font-bold" : "text-red-700 font-bold"}>
                  {r.is_open ? "Open Now" : "Closed"}
                </span>
              </div>
            </div>
          </button>
        ))
      )}
    </div>
  );

  return (
    <div className="min-h-screen w-full flex flex-col bg-[#fffaf5] text-[#172033]">
      {/* Full-Width Top Navigation Bar */}
      <header className="w-full bg-[#FF5200] text-white sticky top-0 z-30 shadow-sm">
        <div className="w-full px-4 sm:px-8 lg:px-12 py-3.5 flex items-center justify-between gap-4">
          <div className="flex items-center gap-4">
            <button
              type="button"
              onClick={() => {
                setSelectedRestaurant(null);
                setActiveNav("home");
              }}
              className="flex items-center gap-2.5 text-left"
            >
              <div className="h-10 w-10 rounded-xl bg-white text-[#FF5200] flex items-center justify-center shadow shrink-0">
                <UtensilsCrossed className="w-5 h-5" />
              </div>
              <div>
                <span className="font-extrabold text-[22px] tracking-tight text-white block leading-none">
                  Twiggy Genie
                </span>
                <span className="text-[11px] font-bold uppercase tracking-wider text-orange-100">
                  {user.diet} • Safe Mode
                </span>
              </div>
            </button>

            {/* Location Selector */}
            <div className="hidden md:flex items-center gap-1.5 text-[14px] bg-white/15 border border-white/25 px-3 py-1.5 rounded-xl">
              <MapPin className="w-4 h-4 text-white" />
              <select
                aria-label="Select delivery city"
                value={cityFilter}
                onChange={(e) => {
                  setCityFilter(e.target.value);
                  loadRestaurants(e.target.value);
                }}
                className="bg-transparent font-semibold text-white focus:outline-none [&>option]:text-[#172033]"
              >
                {CITIES.map((c) => (
                  <option key={c} value={c}>
                    {c}
                  </option>
                ))}
              </select>
            </div>
          </div>

          {/* Desktop Navigation */}
          <nav aria-label="Primary navigation" className="hidden lg:flex items-center gap-1.5">
            {navItems.map((item) => {
              const active = activeNav === item.id;
              return (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => {
                    if (item.id !== "restaurants") setSelectedRestaurant(null);
                    setActiveNav(item.id);
                  }}
                  className={`flex items-center gap-1.5 px-3.5 py-2 rounded-xl text-[14px] font-bold transition ${
                    active
                      ? "bg-[#172033] text-white shadow-sm"
                      : "text-white hover:bg-white/15"
                  }`}
                >
                  {item.icon}
                  <span>{item.label}</span>
                  {item.badge !== undefined && item.badge > 0 && (
                    <span className="ml-0.5 px-1.5 py-0.2 rounded-full text-[11px] font-extrabold bg-white text-[#FF5200]">
                      {item.badge}
                    </span>
                  )}
                </button>
              );
            })}
          </nav>

          {/* Right Actions */}
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={handleLogout}
              className="hidden sm:flex items-center gap-1.5 text-[14px] font-bold text-white bg-[#172033] hover:bg-slate-800 px-4 py-2 rounded-xl shadow-sm transition"
            >
              <LogOut className="w-4 h-4" /> Logout
            </button>
            <button
              type="button"
              aria-label="Toggle navigation menu"
              onClick={() => setMobileMenuOpen((v) => !v)}
              className="lg:hidden p-2 rounded-xl bg-white/15 hover:bg-white/25 text-white"
            >
              {mobileMenuOpen ? <X className="w-5 h-5" /> : <Menu className="w-5 h-5" />}
            </button>
          </div>
        </div>

        {/* Mobile Drawer */}
        {mobileMenuOpen && (
          <div className="lg:hidden border-t border-white/20 bg-[#172033] px-4 py-3 space-y-1.5 shadow-lg">
            {navItems.map((item) => (
              <button
                key={item.id}
                type="button"
                onClick={() => {
                  setActiveNav(item.id);
                  setMobileMenuOpen(false);
                }}
                className={`w-full flex items-center justify-between px-3.5 py-2.5 rounded-xl text-[15px] font-semibold ${
                  activeNav === item.id ? "bg-[#FF5200] text-white" : "text-slate-200 hover:bg-white/10"
                }`}
              >
                <span className="flex items-center gap-2.5">
                  {item.icon} {item.label}
                </span>
                {item.badge !== undefined && item.badge > 0 && (
                  <span className="px-2 py-0.5 rounded-full text-[12px] font-bold bg-white text-[#FF5200]">
                    {item.badge}
                  </span>
                )}
              </button>
            ))}
            <button
              type="button"
              onClick={handleLogout}
              className="w-full flex items-center gap-2.5 px-3.5 py-2.5 rounded-xl text-[15px] font-semibold text-red-300 hover:bg-red-900/40"
            >
              <LogOut className="w-4 h-4" /> Logout
            </button>
          </div>
        )}
      </header>

      {/* Swiggy-Inspired Full-Screen Vibrant Orange Hero (Home View) */}
      {activeNav === "home" && (
        <section className="w-full bg-[#FF5200] text-white relative overflow-hidden pb-14 pt-8 sm:pt-12">
          <div className="w-full px-4 sm:px-8 lg:px-12 relative">
            {/* Hero 3-Column Visual Layout: Left Food Photo | Centered Headline & Search | Right Food Photo */}
            <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-center">
              {/* Left Food Photography */}
              <div className="hidden lg:block lg:col-span-3">
                <div className="rounded-3xl overflow-hidden shadow-2xl border-4 border-white/20 aspect-[4/5] w-full">
                  <img
                    src={HERO_PHOTOS.left}
                    alt="Idli served with sambar and chutney"
                    className="w-full h-full object-cover object-center"
                  />
                </div>
              </div>

              {/* Centered Bold Headline + Location & Search */}
              <div className="lg:col-span-6 text-center space-y-6 px-2 sm:px-6">
                <div className="inline-flex items-center gap-2 px-4 py-1.5 rounded-full bg-white/15 border border-white/25 text-white text-[13px] font-bold">
                  <Sparkles className="w-4 h-4" /> Welcome, {user.name} •{" "}
                  <span className="uppercase">{user.diet}</span> Safe Mode Active
                </div>

                <h1 className="text-[32px] sm:text-[44px] xl:text-[52px] font-extrabold tracking-tight leading-[1.12]">
                  Order food &amp; discover
                  <br className="hidden sm:block" /> safe restaurants.
                  <br className="hidden sm:block" /> Twiggy Genie delivers it!
                </h1>

                {/* Prominent Location Selector + Large Search Bar */}
                <div className="bg-white rounded-2xl p-2 shadow-2xl flex flex-col sm:flex-row gap-2 w-full max-w-4xl mx-auto">
                  <div className="flex items-center gap-2 px-3.5 py-2.5 sm:border-r border-slate-200 text-[#172033]">
                    <MapPin className="w-5 h-5 text-[#FF5200] shrink-0" />
                    <select
                      aria-label="Hero delivery city"
                      value={cityFilter}
                      onChange={(e) => {
                        setCityFilter(e.target.value);
                        loadRestaurants(e.target.value);
                      }}
                      className="bg-transparent font-bold text-[15px] text-[#172033] focus:outline-none"
                    >
                      {CITIES.map((c) => (
                        <option key={c} value={c}>
                          {c}
                        </option>
                      ))}
                    </select>
                  </div>

                  <div className="relative flex-1 flex items-center">
                    <Search className="w-5 h-5 text-slate-400 ml-3 shrink-0" />
                    <input
                      value={searchQuery}
                      onChange={(e) => setSearchQuery(e.target.value)}
                      onKeyDown={(e) => e.key === "Enter" && loadRestaurants()}
                      aria-label="Search for restaurant, item or more"
                      placeholder="Search for restaurant, dish, or cuisine..."
                      className="w-full px-3 py-2.5 text-[15px] text-[#172033] placeholder:text-slate-400 focus:outline-none"
                    />
                  </div>

                  <button
                    type="button"
                    onClick={() => loadRestaurants()}
                    className="px-6 py-3 rounded-xl bg-[#172033] hover:bg-slate-800 text-white font-bold text-[15px] transition shrink-0"
                  >
                    Search
                  </button>
                </div>
              </div>

              {/* Right Food Photography */}
              <div className="hidden lg:block lg:col-span-3">
                <div className="rounded-3xl overflow-hidden shadow-2xl border-4 border-white/20 aspect-[4/5] w-full">
                  <img
                    src={HERO_PHOTOS.right}
                    alt="Indian curry served with rice and naan"
                    className="w-full h-full object-cover object-center"
                  />
                </div>
              </div>
            </div>

            {/* Three Large Visual Feature Cards */}
            <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-3 gap-6 mt-10">
              {/* Card 1: Food Delivery */}
              <button
                type="button"
                onClick={() => setActiveNav("restaurants")}
                className="text-left bg-white text-[#172033] rounded-3xl p-7 min-h-[190px] shadow-xl hover:-translate-y-1 transition-all flex items-center justify-between gap-4 overflow-hidden group"
              >
                <div className="space-y-2 flex-1">
                  <div className="text-[22px] font-extrabold tracking-tight">FOOD DELIVERY</div>
                  <div className="text-[14px] font-semibold text-slate-600 uppercase">
                    FROM TOP RESTAURANTS
                  </div>
                  <span className="inline-block px-3 py-1 rounded-full bg-orange-100 text-[#FF5200] text-[12px] font-extrabold">
                    {restaurants.length} OPEN NOW
                  </span>
                  <div className="pt-2 flex items-center gap-1.5 text-[14px] font-bold text-[#FF5200]">
                    Explore Menus <ArrowRight className="w-4 h-4" />
                  </div>
                </div>
                <div className="w-32 h-32 sm:w-36 sm:h-36 rounded-2xl overflow-hidden shrink-0 shadow-md">
                  <img
                    src={HERO_PHOTOS.delivery}
                    alt="Food delivery dishes"
                    className="w-full h-full object-cover group-hover:scale-105 transition-transform duration-300"
                  />
                </div>
              </button>

              {/* Card 2: Safe Food Discovery */}
              <button
                type="button"
                onClick={() => setActiveNav("profile")}
                className="text-left bg-white text-[#172033] rounded-3xl p-7 min-h-[190px] shadow-xl hover:-translate-y-1 transition-all flex items-center justify-between gap-4 overflow-hidden group"
              >
                <div className="space-y-2 flex-1">
                  <div className="text-[22px] font-extrabold tracking-tight">SAFE DISCOVERY</div>
                  <div className="text-[14px] font-semibold text-slate-600 uppercase">
                    DIET &amp; ALLERGEN GUARD
                  </div>
                  <span className="inline-block px-3 py-1 rounded-full bg-emerald-100 text-emerald-800 text-[12px] font-extrabold uppercase">
                    {user.diet} • {user.allergens.length ? `${user.allergens.length} BLOCKED` : "VERIFIED"}
                  </span>
                  <div className="pt-2 flex items-center gap-1.5 text-[14px] font-bold text-emerald-700">
                    Manage Profile <ArrowRight className="w-4 h-4" />
                  </div>
                </div>
                <div className="w-32 h-32 sm:w-36 sm:h-36 rounded-2xl overflow-hidden shrink-0 shadow-md">
                  <img
                    src={HERO_PHOTOS.safe}
                    alt="Illustrated food plate"
                    className="w-full h-full object-cover group-hover:scale-105 transition-transform duration-300"
                  />
                </div>
              </button>

              {/* Card 3: Genie AI Ordering */}
              <button
                type="button"
                onClick={() => setActiveNav("genie")}
                className="text-left bg-white text-[#172033] rounded-3xl p-7 min-h-[190px] shadow-xl hover:-translate-y-1 transition-all flex items-center justify-between gap-4 overflow-hidden group"
              >
                <div className="space-y-2 flex-1">
                  <div className="text-[22px] font-extrabold tracking-tight">GENIE AI</div>
                  <div className="text-[14px] font-semibold text-slate-600 uppercase">
                    CONVERSATIONAL MCP ORDERING
                  </div>
                  <span className="inline-block px-3 py-1 rounded-full bg-slate-900 text-white text-[12px] font-extrabold">
                    8 AUTHENTICATED MCP TOOLS
                  </span>
                  <div className="pt-2 flex items-center gap-1.5 text-[14px] font-bold text-[#172033]">
                    Chat with Genie <ArrowRight className="w-4 h-4" />
                  </div>
                </div>
                <div className="w-32 h-32 sm:w-36 sm:h-36 rounded-2xl overflow-hidden shrink-0 shadow-md">
                  <img
                    src={HERO_PHOTOS.genie}
                    alt="Gulab jamun dessert"
                    className="w-full h-full object-cover group-hover:scale-105 transition-transform duration-300"
                  />
                </div>
              </button>
            </div>
          </div>
        </section>
      )}

      {/* Feedback Banners */}
      {(bannerError || bannerSuccess) && (
        <div className="w-full px-4 sm:px-8 lg:px-12 pt-4 space-y-2">
          {bannerError && (
            <div
              role="alert"
              className="bg-red-50 border border-red-200 text-red-800 px-4 py-3 rounded-xl text-[14px] font-medium flex items-center justify-between"
            >
              <span className="flex items-center gap-2">
                <AlertTriangle className="w-5 h-5 text-red-600 shrink-0" /> {bannerError}
              </span>
              <button type="button" onClick={() => setBannerError(null)} className="underline font-semibold ml-4">
                Dismiss
              </button>
            </div>
          )}
          {bannerSuccess && (
            <div
              role="status"
              className="bg-emerald-50 border border-emerald-200 text-emerald-900 px-4 py-3 rounded-xl text-[14px] font-medium flex items-center justify-between"
            >
              <span className="flex items-center gap-2">
                <Check className="w-5 h-5 text-emerald-600 shrink-0" /> {bannerSuccess}
              </span>
              <button type="button" onClick={() => setBannerSuccess(null)} className="underline font-semibold ml-4">
                Dismiss
              </button>
            </div>
          )}
        </div>
      )}

      {/* Main Content */}
      <main className="flex-1 w-full px-4 sm:px-8 lg:px-12 py-8 space-y-12">
        {activeNav === "home" && (
          <>
            {/* 1. Popular Food Categories with Circular Food Photographs */}
            <section className="space-y-5">
              <div className="flex items-center justify-between">
                <h2 className="text-[26px] font-extrabold text-[#172033]">
                  Order our best food options
                </h2>
                {cuisineFilter && (
                  <button
                    type="button"
                    onClick={() => {
                      setCuisineFilter("");
                      loadRestaurants(undefined, "");
                    }}
                    className="text-[15px] font-bold text-[#FF5200] hover:underline"
                  >
                    Show all cuisines
                  </button>
                )}
              </div>

              <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-8 gap-5">
                {CUISINES.map((c) => {
                  const selected = cuisineFilter === c;
                  return (
                    <button
                      key={c}
                      type="button"
                      onClick={() => {
                        const next = selected ? "" : c;
                        setCuisineFilter(next);
                        loadRestaurants(undefined, next);
                      }}
                      className="flex flex-col items-center gap-3 group"
                    >
                      <div
                        className={`w-28 h-28 sm:w-32 sm:h-32 rounded-full overflow-hidden border-4 transition-all shadow-md group-hover:scale-105 ${
                          selected ? "border-[#FF5200] ring-4 ring-orange-200" : "border-white"
                        }`}
                      >
                        <img
                          src={CUISINE_PHOTOS[c]}
                          alt={c}
                          loading="lazy"
                          className="w-full h-full object-cover object-center"
                        />
                      </div>
                      <span
                        className={`text-[15px] font-bold ${
                          selected ? "text-[#FF5200]" : "text-[#172033]"
                        }`}
                      >
                        {c}
                      </span>
                    </button>
                  );
                })}
              </div>
            </section>

            {/* 2. Special Offers Strip */}
            <section className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-3 gap-5">
              {OFFERS.map((offer) => (
                <div
                  key={offer.tag}
                  className={`rounded-2xl bg-gradient-to-r ${offer.bg} text-white p-6 shadow-md flex items-center justify-between gap-4`}
                >
                  <div>
                    <div className="inline-flex items-center gap-1 text-[11px] font-bold uppercase tracking-wider bg-black/20 px-2.5 py-0.5 rounded-full">
                      <Tag className="w-3 h-3" /> {offer.tag}
                    </div>
                    <h3 className="text-[20px] font-bold mt-2">{offer.title}</h3>
                    <p className="text-[14px] text-white/90 mt-0.5">{offer.subtitle}</p>
                  </div>
                  <Flame className="w-10 h-10 text-white/80 shrink-0" />
                </div>
              ))}
            </section>

            {/* 3. Recommended Dishes with Large Food Images */}
            {recommendedDishes.length > 0 && (
              <section className="space-y-5">
                <div className="flex items-center justify-between">
                  <div>
                    <h2 className="text-[26px] font-extrabold text-[#172033]">
                      Recommended Dishes for You
                    </h2>
                    <p className="text-[15px] text-slate-600">
                      Safe choices tailored for{" "}
                      <span className="uppercase font-bold text-[#172033]">{user.diet}</span> in{" "}
                      {cityFilter || user.city}
                    </p>
                  </div>
                  <button
                    type="button"
                    onClick={() => setActiveNav("restaurants")}
                    className="text-[15px] font-bold text-[#FF5200] hover:underline"
                  >
                    Explore all →
                  </button>
                </div>

                <div className="grid grid-cols-[repeat(auto-fit,minmax(250px,1fr))] gap-6">
                  {recommendedDishes.map((d) => (
                    <div
                      key={d.id}
                      className="bg-white rounded-3xl border border-slate-200/90 overflow-hidden shadow-sm hover:-translate-y-1 hover:shadow-xl transition-all duration-300 flex flex-col justify-between"
                    >
                      <FoodBanner
                        cuisine={d.cuisine}
                        dishId={d.id}
                        dishName={d.name}
                        aspectClass="aspect-[4/3]"
                        badge={`★ ${d.rating}`}
                        bottomLeftBadge={`${d.prep_minutes}m prep`}
                      />
                      <div className="p-5 flex-1 flex flex-col justify-between gap-3">
                        <div>
                          <div className="flex items-center justify-between gap-2">
                            <span
                              className={`text-[11px] font-bold px-2.5 py-0.5 rounded-full uppercase ${
                                d.veg_type === "veg"
                                  ? "bg-emerald-100 text-emerald-800"
                                  : d.veg_type === "egg"
                                  ? "bg-amber-100 text-amber-800"
                                  : "bg-red-100 text-red-800"
                              }`}
                            >
                              {d.veg_type}
                            </span>
                            {d.jain_friendly && (
                              <span className="text-[12px] font-semibold text-emerald-700">
                                Jain Friendly
                              </span>
                            )}
                          </div>
                          <h3 className="font-bold text-[18px] text-[#172033] mt-2">{d.name}</h3>
                          <p className="text-[14px] text-slate-600">{d.restaurant_name}</p>
                        </div>

                        <div className="flex items-center justify-between pt-3 border-t border-slate-100">
                          <span className="font-extrabold text-[18px] text-[#172033]">
                            ₹{d.price}
                          </span>
                          <button
                            type="button"
                            onClick={() => handleAddToCart(d.id, d.name)}
                            className="px-4 py-2 rounded-xl bg-[#FF5200] hover:bg-[#EA580C] text-white text-[14px] font-bold shadow-sm transition"
                          >
                            + Add
                          </button>
                        </div>
                      </div>
                    </div>
                  ))}
                </div>
              </section>
            )}

            {/* 4. Popular Restaurants Grid */}
            <section className="space-y-5">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h2 className="text-[26px] font-extrabold text-[#172033]">
                    Popular Restaurants in {cityFilter || user.city}
                  </h2>
                  <p className="text-[15px] text-slate-600">
                    Click any restaurant to browse its full safe menu
                  </p>
                </div>
                <button
                  type="button"
                  onClick={() => setActiveNav("restaurants")}
                  className="px-5 py-2.5 rounded-xl bg-white border border-slate-200 hover:border-[#FF5200] text-[14px] font-bold text-[#172033] transition"
                >
                  View All ({restaurants.length})
                </button>
              </div>
              {renderRestaurantGrid(restaurants.slice(0, 8))}
            </section>
          </>
        )}

        {activeNav === "restaurants" && (
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
            <div className="lg:col-span-8 space-y-5">
              {/* Filter Bar */}
              <div className="bg-white p-4 rounded-2xl border border-slate-200 shadow-sm flex flex-wrap gap-3 items-center">
                <div className="w-full sm:flex-1 sm:min-w-[200px] relative">
                  <Search className="w-4 h-4 text-slate-400 absolute left-3.5 top-3.5" />
                  <input
                    value={searchQuery}
                    onChange={(e) => setSearchQuery(e.target.value)}
                    onKeyDown={(e) => e.key === "Enter" && loadRestaurants()}
                    placeholder="Search restaurants or cuisine..."
                    className="w-full pl-10 pr-4 py-2.5 text-[15px] rounded-xl border border-slate-300"
                  />
                </div>
                <select
                  value={cuisineFilter}
                  onChange={(e) => setCuisineFilter(e.target.value)}
                  className="text-[14px] font-medium border border-slate-300 rounded-xl px-3.5 py-2.5 bg-white"
                >
                  <option value="">All Cuisines</option>
                  {CUISINES.map((c) => (
                    <option key={c} value={c}>
                      {c}
                    </option>
                  ))}
                </select>
                <label className="flex items-center gap-2 text-[14px] font-medium px-2 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={vegOnly}
                    onChange={(e) => setVegOnly(e.target.checked)}
                    className="w-4 h-4 accent-[#FF5200]"
                  />
                  Veg Only
                </label>
                <button
                  type="button"
                  onClick={() => loadRestaurants()}
                  className="px-5 py-2.5 rounded-xl bg-[#FF5200] hover:bg-[#EA580C] text-white text-[14px] font-bold transition"
                >
                  Search
                </button>
              </div>

              {selectedRestaurant ? (
                <div className="bg-white rounded-3xl border border-slate-200 shadow-sm overflow-hidden">
                  <FoodBanner
                    cuisine={selectedRestaurant.cuisine}
                    restaurantId={selectedRestaurant.id}
                    aspectClass="aspect-[21/7]"
                    badge={`★ ${selectedRestaurant.rating}`}
                    bottomLeftBadge={`${selectedRestaurant.estimated_delivery_minutes ?? 25} mins delivery`}
                  />
                  <div className="p-6 space-y-5">
                    <div className="flex flex-wrap items-start justify-between gap-3 border-b border-slate-200 pb-4">
                      <div>
                        <button
                          type="button"
                          onClick={() => setSelectedRestaurant(null)}
                          className="inline-flex items-center gap-1.5 text-[14px] font-semibold text-[#FF5200] hover:underline mb-2"
                        >
                          <ArrowLeft className="w-4 h-4" /> Back to restaurants
                        </button>
                        <h2 className="text-[28px] font-extrabold text-[#172033]">
                          {selectedRestaurant.name}
                        </h2>
                        <p className="text-[15px] text-slate-600">
                          {selectedRestaurant.cuisine} • {selectedRestaurant.city} •{" "}
                          {selectedRestaurant.open_hours}
                        </p>
                      </div>
                      <label className="flex items-center gap-2 text-[14px] font-medium bg-orange-50 px-3.5 py-2 rounded-xl border border-orange-200 cursor-pointer">
                        <input
                          type="checkbox"
                          checked={safeMenuOnly}
                          onChange={(e) => setSafeMenuOnly(e.target.checked)}
                          className="w-4 h-4 accent-[#FF5200]"
                        />
                        Safe for my profile
                      </label>
                    </div>

                    {loadingMenu ? (
                      <p className="text-[15px] text-slate-600 py-8 text-center">Loading menu...</p>
                    ) : dishes.length === 0 ? (
                      <p className="text-[15px] text-slate-600 py-8 text-center">
                        No dishes match your safety filters.
                      </p>
                    ) : (
                      <div className="grid grid-cols-[repeat(auto-fit,minmax(240px,1fr))] gap-4">
                        {dishes.map((d) => (
                          <div
                            key={d.id}
                            className="rounded-2xl border border-slate-200 overflow-hidden flex flex-col justify-between hover:border-[#FF5200] hover:shadow-md transition bg-white"
                          >
                            <FoodBanner
                              cuisine={selectedRestaurant.cuisine}
                              dishId={d.id}
                              dishName={d.name}
                              aspectClass="aspect-[4/3]"
                              badge={`★ ${d.rating}`}
                            />
                            <div className="p-4 flex-1 flex flex-col justify-between gap-3">
                              <div>
                                <div className="flex items-center justify-between gap-2">
                                  <span
                                    className={`text-[11px] font-bold px-2 py-0.5 rounded-full uppercase ${
                                      d.veg_type === "veg"
                                        ? "bg-emerald-100 text-emerald-800"
                                        : d.veg_type === "egg"
                                        ? "bg-amber-100 text-amber-800"
                                        : "bg-red-100 text-red-800"
                                    }`}
                                  >
                                    {d.veg_type}
                                  </span>
                                  <span className="text-[12px] text-slate-600">
                                    Spice {d.spice_level}/5 • {d.prep_minutes}m
                                  </span>
                                </div>
                                <h3 className="font-bold text-[17px] text-[#172033] mt-1.5">
                                  {d.name}
                                </h3>
                                {d.allergens && d.allergens.length > 0 && (
                                  <p className="text-[12px] font-medium text-red-700 mt-1">
                                    Allergens: {d.allergens.join(", ")}
                                  </p>
                                )}
                              </div>
                              <div className="flex items-center justify-between pt-3 border-t border-slate-100">
                                <span className="font-extrabold text-[17px] text-[#172033]">
                                  ₹{d.price}
                                </span>
                                <button
                                  type="button"
                                  onClick={() => handleAddToCart(d.id, d.name)}
                                  className="px-4 py-2 rounded-xl bg-[#FF5200] hover:bg-[#EA580C] text-white text-[14px] font-bold transition"
                                >
                                  + Add to Cart
                                </button>
                              </div>
                            </div>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                </div>
              ) : (
                renderRestaurantGrid(restaurants)
              )}
            </div>
            <aside className="lg:col-span-4 space-y-5">{renderCartCard()}</aside>
          </div>
        )}

        {activeNav === "genie" && (
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
            <div className="lg:col-span-7">
              <GenieChat token={token} onActionCompleted={refreshCartAndOrders} />
            </div>
            <div className="lg:col-span-5 space-y-5">
              {renderCartCard()}
              <OrderTracker
                orders={orders.slice(0, 2)}
                onRefresh={refreshCartAndOrders}
                onCancel={handleCancelOrder}
              />
            </div>
          </div>
        )}

        {activeNav === "cart" && <div className="max-w-3xl mx-auto">{renderCartCard()}</div>}

        {activeNav === "orders" && (
          <div className="max-w-4xl mx-auto">
            <OrderTracker
              orders={orders}
              onRefresh={refreshCartAndOrders}
              onCancel={handleCancelOrder}
            />
          </div>
        )}

        {activeNav === "profile" && (
          <div className="max-w-2xl mx-auto bg-white rounded-3xl border border-slate-200 shadow-sm p-6 sm:p-8 space-y-6">
            <div>
              <h2 className="text-[28px] font-bold text-[#172033]">Your Food Safety Profile</h2>
              <p className="text-[15px] text-slate-600 mt-1">
                Changes apply immediately to menu filtering, cart checks, MCP tools, and Genie AI.
              </p>
            </div>
            <form onSubmit={handleSaveProfile} className="space-y-5">
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div>
                  <label className="block text-[15px] font-semibold mb-1.5">Name</label>
                  <input
                    value={profileName}
                    onChange={(e) => setProfileName(e.target.value)}
                    className="w-full rounded-xl border border-slate-300 px-4 py-2.5 text-[15px]"
                  />
                </div>
                <div>
                  <label className="block text-[15px] font-semibold mb-1.5">City</label>
                  <select
                    value={profileCity}
                    onChange={(e) => setProfileCity(e.target.value)}
                    className="w-full rounded-xl border border-slate-300 px-4 py-2.5 text-[15px] bg-white"
                  >
                    {CITIES.map((c) => (
                      <option key={c} value={c}>
                        {c}
                      </option>
                    ))}
                  </select>
                </div>
              </div>
              <div>
                <label className="block text-[15px] font-semibold mb-1.5">Budget (₹)</label>
                <input
                  type="number"
                  min={0}
                  value={profileBudget}
                  onChange={(e) => setProfileBudget(e.target.value)}
                  className="w-full rounded-xl border border-slate-300 px-4 py-2.5 text-[15px]"
                />
              </div>
              <div>
                <span className="block text-[15px] font-semibold mb-2">Dietary Preference</span>
                <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5">
                  {DIETS.map((d) => (
                    <button
                      key={d}
                      type="button"
                      onClick={() => setProfileDiet(d)}
                      className={`py-2.5 px-3 rounded-xl border-2 text-[14px] font-bold uppercase ${
                        profileDiet === d
                          ? "border-[#FF5200] bg-orange-50 text-[#172033]"
                          : "border-slate-200 text-slate-700"
                      }`}
                    >
                      {d}
                    </button>
                  ))}
                </div>
              </div>
              <div>
                <span className="block text-[15px] font-semibold mb-2">Blocked Allergens</span>
                <div className="flex flex-wrap gap-2">
                  {ALLERGENS.map((a) => {
                    const selected = profileAllergens.includes(a);
                    return (
                      <button
                        key={a}
                        type="button"
                        onClick={() =>
                          setProfileAllergens((p) =>
                            p.includes(a) ? p.filter((x) => x !== a) : [...p, a]
                          )
                        }
                        className={`px-3.5 py-2 rounded-full text-[14px] font-medium border capitalize ${
                          selected
                            ? "bg-[#172033] border-[#172033] text-white"
                            : "bg-white border-slate-300 text-[#172033]"
                        }`}
                      >
                        {a.replace("_", " ")}
                      </button>
                    );
                  })}
                </div>
              </div>
              <button
                type="submit"
                disabled={savingProfile}
                className="w-full py-3.5 rounded-xl bg-[#FF5200] hover:bg-[#EA580C] text-white font-bold text-[16px] transition disabled:opacity-60"
              >
                {savingProfile ? "Saving..." : "Save Profile"}
              </button>
            </form>
          </div>
        )}
      </main>

      {/* Floating Genie AI Assistant Launcher & Drawer */}
      {activeNav !== "genie" && (
        <>
          <button
            type="button"
            onClick={() => setGenieDrawerOpen((v) => !v)}
            className="fixed bottom-5 right-5 z-40 flex items-center gap-2.5 px-5 py-3.5 rounded-full bg-[#172033] hover:bg-[#FF5200] text-white font-bold text-[15px] shadow-2xl transition-all"
          >
            <Sparkles className="w-5 h-5 text-[#FF5200]" />
            <span>{genieDrawerOpen ? "Close Genie AI" : "Ask Genie AI"}</span>
          </button>

          {genieDrawerOpen && (
            <div className="fixed bottom-20 right-5 z-40 w-[calc(100vw-2.5rem)] sm:w-[440px] shadow-2xl rounded-2xl overflow-hidden border border-slate-200">
              <GenieChat token={token} onActionCompleted={refreshCartAndOrders} />
            </div>
          )}
        </>
      )}
    </div>
  );
}

export default App;
