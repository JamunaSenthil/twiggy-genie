import React, { useState } from "react";
import {
  AlertCircle,
  Check,
  ChefHat,
  Clock,
  Loader2,
  Lock,
  MapPin,
  ShieldCheck,
  Sparkles,
  UserCheck,
  UtensilsCrossed,
  Wallet,
} from "lucide-react";
import { api } from "../api";
import { UserProfile } from "../types";

const CITIES = ["Bengaluru", "Mumbai", "Delhi", "Hyderabad", "Chennai", "Pune"];
const ALLERGENS = ["peanut", "dairy", "gluten", "shellfish", "tree_nut", "soy", "egg"];
const DIETS: { value: UserProfile["diet"]; label: string; desc: string }[] = [
  { value: "veg", label: "Veg", desc: "Plant & dairy" },
  { value: "jain", label: "Jain", desc: "Jain-verified" },
  { value: "eggetarian", label: "Eggetarian", desc: "Veg + egg" },
  { value: "nonveg", label: "Non-Veg", desc: "All dishes" },
];

const FEATURED_CUISINES = [
  { name: "South Indian", emoji: "🥞", note: "Dosas, Idli & Filter Coffee" },
  { name: "Biryani", emoji: "🍚", note: "Aromatic Dum Specials" },
  { name: "North Indian", emoji: "🍛", note: "Curries & Tandoor" },
  { name: "Healthy", emoji: "🥗", note: "Fresh Wholesome Bowls" },
];

interface AuthPanelProps {
  onAuthenticated: (token: string, user: UserProfile) => void;
}

export const AuthPanel: React.FC<AuthPanelProps> = ({ onAuthenticated }) => {
  const [mode, setMode] = useState<"guest" | "login" | "signup">("guest");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [name, setName] = useState("Foodie");
  const [diet, setDiet] = useState<UserProfile["diet"]>("veg");
  const [city, setCity] = useState("Bengaluru");
  const [budget, setBudget] = useState<string>("500");
  const [allergens, setAllergens] = useState<string[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const toggleAllergen = (a: string) => {
    setAllergens((prev) => (prev.includes(a) ? prev.filter((x) => x !== a) : [...prev, a]));
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      const parsedBudget = budget.trim() ? Number(budget) : null;
      if (mode === "guest") {
        const { token } = await api.createGuestToken({ diet, allergens, city, budget: parsedBudget });
        const user = await api.getMe(token);
        onAuthenticated(token, user);
      } else if (mode === "signup") {
        const res = await api.signup({ email, password, name, diet, allergens, city, budget: parsedBudget });
        onAuthenticated(res.token, res.user);
      } else {
        const res = await api.login(email, password);
        onAuthenticated(res.token, res.user);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Authentication failed");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen flex flex-col bg-slate-50 text-[#172033]">
      {/* Full-width Navigation Bar */}
      <header className="w-full bg-[#172033] text-white border-b border-white/10">
        <div className="w-full px-4 sm:px-8 lg:px-12 py-4 flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-3.5">
            <div className="h-11 w-11 rounded-xl bg-[#F97316] text-white flex items-center justify-center shadow-md shrink-0">
              <UtensilsCrossed className="w-6 h-6" />
            </div>
            <div>
              <span className="text-[22px] font-bold tracking-tight block leading-none">
                Twiggy Genie
              </span>
              <span className="text-[13px] text-slate-300 mt-1 block">
                AI-Powered Food Ordering &amp; MCP Platform
              </span>
            </div>
          </div>

          <div className="flex items-center gap-2">
            {(
              [
                { id: "guest", label: "Quick Start" },
                { id: "login", label: "Login" },
                { id: "signup", label: "Sign Up" },
              ] as const
            ).map((tab) => (
              <button
                key={tab.id}
                type="button"
                onClick={() => {
                  setMode(tab.id);
                  setError(null);
                }}
                className={`px-4 py-2 rounded-xl text-[14px] font-semibold transition ${
                  mode === tab.id
                    ? "bg-[#F97316] text-white shadow-sm"
                    : "bg-white/10 text-slate-200 hover:bg-white/20"
                }`}
              >
                {tab.label}
              </button>
            ))}
          </div>
        </div>
      </header>

      {/* Full-Viewport Split Hero + Onboarding */}
      <main className="flex-1 w-full px-4 sm:px-8 lg:px-12 py-8 lg:py-12 grid grid-cols-1 lg:grid-cols-12 gap-8 lg:gap-12 items-center">
        {/* Left Hero Showcase (6 cols) */}
        <section className="lg:col-span-6 space-y-6">
          <div className="inline-flex items-center gap-2 px-3.5 py-1.5 rounded-full bg-orange-100 text-[#EA580C] text-[14px] font-semibold">
            <Sparkles className="w-4 h-4" /> 120 Restaurants • 3,000 Dishes • 6 Cities
          </div>

          <h1 className="text-[30px] sm:text-[36px] font-extrabold text-[#172033] tracking-tight leading-tight">
            Crave-Worthy Food Delivery,{" "}
            <span className="text-[#F97316]">Verified for Your Diet.</span>
          </h1>

          <p className="text-[16px] sm:text-[17px] text-slate-700 leading-relaxed">
            Discover top-rated restaurants, chat with our MCP-powered Genie AI assistant, and order
            with strict backend protection against allergens, dietary conflicts, and unconfirmed checkouts.
          </p>

          {/* Visual Cuisine Grid */}
          <div className="grid grid-cols-2 gap-3.5">
            {FEATURED_CUISINES.map((c) => (
              <div
                key={c.name}
                className="bg-white rounded-2xl border border-slate-200 p-4 shadow-sm flex items-center gap-3.5"
              >
                <div className="h-12 w-12 rounded-xl bg-orange-50 border border-orange-100 flex items-center justify-center text-2xl shrink-0">
                  {c.emoji}
                </div>
                <div>
                  <div className="text-[15px] font-bold text-[#172033]">{c.name}</div>
                  <div className="text-[13px] text-slate-600">{c.note}</div>
                </div>
              </div>
            ))}
          </div>

          {/* Trust Highlights */}
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 pt-2">
            <div className="flex items-center gap-2.5 text-[14px] font-medium text-[#172033]">
              <ShieldCheck className="w-5 h-5 text-emerald-600 shrink-0" />
              <span>Allergen &amp; Diet Guard</span>
            </div>
            <div className="flex items-center gap-2.5 text-[14px] font-medium text-[#172033]">
              <ChefHat className="w-5 h-5 text-[#F97316] shrink-0" />
              <span>Genie AI + MCP Trace</span>
            </div>
            <div className="flex items-center gap-2.5 text-[14px] font-medium text-[#172033]">
              <Clock className="w-5 h-5 text-[#172033] shrink-0" />
              <span>Live Order Tracking</span>
            </div>
          </div>
        </section>

        {/* Right Onboarding / Auth Card (6 cols) */}
        <section className="lg:col-span-6 bg-white rounded-3xl shadow-xl border border-slate-200 p-6 sm:p-8 space-y-6">
          <div>
            <h2 className="text-[24px] sm:text-[26px] font-bold text-[#172033]">
              {mode === "guest"
                ? "Quick Start Setup"
                : mode === "signup"
                ? "Create Your Account"
                : "Welcome Back"}
            </h2>
            <p className="text-[15px] text-slate-600 mt-1">
              {mode === "guest"
                ? "Set your city, budget, and food safety preferences to enter the dashboard."
                : mode === "signup"
                ? "Save your dietary profile and order history."
                : "Log in with your email and password."}
            </p>
          </div>

          <form onSubmit={handleSubmit} className="space-y-5">
            {mode !== "guest" && (
              <div className="space-y-4">
                {mode === "signup" && (
                  <div>
                    <label htmlFor="auth-name" className="block text-[15px] font-semibold text-[#172033] mb-1.5">
                      Full Name
                    </label>
                    <input
                      id="auth-name"
                      required
                      value={name}
                      onChange={(e) => setName(e.target.value)}
                      className="w-full rounded-xl border border-slate-300 bg-white px-4 py-2.5 text-[15px] text-[#172033] placeholder:text-slate-400 hover:border-slate-400 transition"
                      placeholder="Your name"
                    />
                  </div>
                )}

                <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                  <div>
                    <label htmlFor="auth-email" className="block text-[15px] font-semibold text-[#172033] mb-1.5">
                      Email Address
                    </label>
                    <input
                      id="auth-email"
                      type="email"
                      required
                      value={email}
                      onChange={(e) => setEmail(e.target.value)}
                      className="w-full rounded-xl border border-slate-300 bg-white px-4 py-2.5 text-[15px] text-[#172033] placeholder:text-slate-400 hover:border-slate-400 transition"
                      placeholder="you@example.com"
                    />
                  </div>
                  <div>
                    <label htmlFor="auth-password" className="block text-[15px] font-semibold text-[#172033] mb-1.5">
                      Password
                    </label>
                    <div className="relative">
                      <Lock className="w-4 h-4 text-slate-400 absolute left-3.5 top-3.5 pointer-events-none" />
                      <input
                        id="auth-password"
                        type="password"
                        required
                        minLength={6}
                        value={password}
                        onChange={(e) => setPassword(e.target.value)}
                        className="w-full rounded-xl border border-slate-300 bg-white pl-10 pr-4 py-2.5 text-[15px] text-[#172033] placeholder:text-slate-400 hover:border-slate-400 transition"
                        placeholder="Min 6 characters"
                      />
                    </div>
                  </div>
                </div>
              </div>
            )}

            {mode !== "login" && (
              <div className="space-y-5">
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                  <div>
                    <label htmlFor="auth-city" className="block text-[15px] font-semibold text-[#172033] mb-1.5">
                      Delivery City
                    </label>
                    <div className="relative">
                      <MapPin className="w-4 h-4 text-[#F97316] absolute left-3.5 top-3.5 pointer-events-none" />
                      <select
                        id="auth-city"
                        value={city}
                        onChange={(e) => setCity(e.target.value)}
                        className="w-full rounded-xl border border-slate-300 bg-white pl-10 pr-4 py-2.5 text-[15px] font-medium text-[#172033] hover:border-slate-400 transition"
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
                    <label htmlFor="auth-budget" className="block text-[15px] font-semibold text-[#172033] mb-1.5">
                      Order Budget (₹)
                    </label>
                    <div className="relative">
                      <Wallet className="w-4 h-4 text-[#F97316] absolute left-3.5 top-3.5 pointer-events-none" />
                      <input
                        id="auth-budget"
                        type="number"
                        min={0}
                        value={budget}
                        onChange={(e) => setBudget(e.target.value)}
                        className="w-full rounded-xl border border-slate-300 bg-white pl-10 pr-4 py-2.5 text-[15px] font-medium text-[#172033] placeholder:text-slate-400 hover:border-slate-400 transition"
                        placeholder="e.g. 500"
                      />
                    </div>
                  </div>
                </div>

                <div>
                  <span className="block text-[15px] font-semibold text-[#172033] mb-2">
                    Dietary Preference
                  </span>
                  <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5">
                    {DIETS.map((d) => {
                      const selected = diet === d.value;
                      return (
                        <button
                          key={d.value}
                          type="button"
                          aria-pressed={selected}
                          onClick={() => setDiet(d.value)}
                          className={`p-3 rounded-xl border-2 text-left transition-all ${
                            selected
                              ? "border-[#F97316] bg-orange-50 text-[#172033] shadow-sm"
                              : "border-slate-200 bg-white text-slate-700 hover:border-slate-300 hover:bg-slate-50"
                          }`}
                        >
                          <div className="flex items-center justify-between">
                            <span className="text-[14px] font-bold">{d.label}</span>
                            {selected && <Check className="w-4 h-4 text-[#F97316]" />}
                          </div>
                          <div className="text-[12px] text-slate-600 mt-0.5">{d.desc}</div>
                        </button>
                      );
                    })}
                  </div>
                </div>

                <div>
                  <span className="block text-[15px] font-semibold text-[#172033] mb-2">
                    Allergens to Block{" "}
                    <span className="text-[13px] font-normal text-slate-600">(optional)</span>
                  </span>
                  <div className="flex flex-wrap gap-2">
                    {ALLERGENS.map((a) => {
                      const selected = allergens.includes(a);
                      return (
                        <button
                          key={a}
                          type="button"
                          aria-pressed={selected}
                          onClick={() => toggleAllergen(a)}
                          className={`px-3.5 py-2 rounded-full text-[14px] font-medium border capitalize transition-all flex items-center gap-1.5 ${
                            selected
                              ? "bg-[#172033] border-[#172033] text-white shadow-sm"
                              : "bg-white border-slate-300 text-[#172033] hover:border-[#F97316] hover:bg-orange-50/50"
                          }`}
                        >
                          {selected && <Check className="w-3.5 h-3.5 text-[#F97316]" />}
                          {a.replace("_", " ")}
                        </button>
                      );
                    })}
                  </div>
                </div>
              </div>
            )}

            {error && (
              <div
                role="alert"
                className="rounded-xl bg-red-50 border border-red-200 px-4 py-3 text-[14px] text-red-800 flex items-center gap-2.5"
              >
                <AlertCircle className="w-5 h-5 text-red-600 shrink-0" />
                <span>{error}</span>
              </div>
            )}

            <button
              type="submit"
              disabled={loading}
              className="w-full py-3.5 px-5 rounded-xl bg-[#F97316] hover:bg-[#EA580C] active:scale-[0.99] text-white font-bold text-[16px] shadow-md hover:shadow-lg transition-all disabled:opacity-60 flex items-center justify-center gap-2.5"
            >
              {loading ? (
                <>
                  <Loader2 className="w-5 h-5 animate-spin" />
                  <span>Starting Session...</span>
                </>
              ) : (
                <>
                  <UserCheck className="w-5 h-5" />
                  <span>
                    {mode === "guest"
                      ? "Start Isolated Session"
                      : mode === "signup"
                      ? "Create Account & Enter Dashboard"
                      : "Log In to Dashboard"}
                  </span>
                </>
              )}
            </button>
          </form>
        </section>
      </main>
    </div>
  );
};
