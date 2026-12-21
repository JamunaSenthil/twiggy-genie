import React, { useState } from "react";
import { Check, Clock3, RefreshCw, Truck, XCircle } from "lucide-react";
import { getDishPhotoById } from "./FoodVisual";
import { Order } from "../types";

const STAGES: Order["status"][] = [
  "PLACED",
  "ACCEPTED",
  "PREPARING",
  "OUT_FOR_DELIVERY",
  "DELIVERED",
];
const STAGE_LABELS = ["Placed", "Accepted", "Preparing", "On the way", "Delivered"];

interface OrderTrackerProps {
  orders: Order[];
  onRefresh: () => Promise<void>;
  onCancel: (orderId: string) => void;
}

export const OrderTracker: React.FC<OrderTrackerProps> = ({ orders, onRefresh, onCancel }) => {
  const [refreshing, setRefreshing] = useState(false);
  const [cancellingId, setCancellingId] = useState<string | null>(null);

  const refresh = async () => {
    setRefreshing(true);
    try {
      await onRefresh();
    } finally {
      setRefreshing(false);
    }
  };

  const cancel = async (orderId: string) => {
    setCancellingId(orderId);
    try {
      await onCancel(orderId);
    } finally {
      setCancellingId(null);
    }
  };

  return (
    <div className="space-y-4 rounded-2xl border border-orange-100 bg-white p-4 shadow-sm sm:p-5">
      <div className="flex items-center justify-between">
        <div>
          <p className="text-xs font-bold uppercase tracking-[.18em] text-[#EA580C]">Keep an eye on it</p>
          <h2 className="mt-1 font-extrabold text-[19px] tracking-tight text-[#172033]">Your orders</h2>
        </div>
        <button
          type="button"
          onClick={refresh}
          disabled={refreshing}
          className="flex min-h-10 items-center gap-1.5 rounded-lg px-2.5 py-1 text-[13px] font-semibold text-[#C2410C] transition hover:bg-orange-50 disabled:opacity-60"
        >
          <RefreshCw className={`h-4 w-4 ${refreshing ? "animate-spin" : ""}`} /> {refreshing ? "Refreshing" : "Refresh"}
        </button>
      </div>

      {orders.length === 0 ? (
        <div className="rounded-xl border border-dashed border-slate-300 bg-slate-50 px-5 py-8 text-center">
          <div className="mx-auto flex h-10 w-10 items-center justify-center rounded-full bg-orange-100 text-[#C2410C]"><Truck className="h-5 w-5" /></div>
          <p className="mt-3 font-bold text-[#172033]">Your next great meal starts here</p>
          <p className="mt-1 text-sm text-slate-600">Confirmed orders will appear here with live delivery progress.</p>
        </div>
      ) : (
        <div className="space-y-3.5">
          {orders.map((order) => {
            const isCancelled = order.status === "CANCELLED";
            const currentIdx = STAGES.indexOf(order.status);

            return (
              <article key={order.id} className="space-y-3 rounded-xl border border-slate-200 bg-white p-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <div className="text-[15px] font-bold text-[#172033]">
                      {order.restaurant_name}
                    </div>
                    <div className="mt-1 text-[12px] text-slate-600">
                      {order.id} · ₹{order.total_amount} · {order.delivery_city}
                    </div>
                  </div>
                  <span
                    className={`text-[12px] font-bold px-3 py-1 rounded-full ${
                      isCancelled
                        ? "bg-red-100 text-red-800"
                        : order.status === "DELIVERED"
                        ? "bg-emerald-100 text-emerald-800"
                        : "bg-orange-100 text-[#EA580C]"
                    }`}
                  >
                    {order.status.replace(/_/g, " ")}
                  </span>
                </div>

                <div className="flex flex-wrap gap-2">
                  {order.items.map((item) => (
                    <div
                      key={item.dish_id}
                      className="flex min-w-0 items-center gap-2 rounded-xl bg-slate-50 p-2 text-[13px] text-slate-700"
                    >
                      <img
                        src={getDishPhotoById(item.dish_id)}
                        alt={item.dish_name}
                        loading="lazy"
                        className="h-10 w-10 shrink-0 rounded-lg object-cover"
                      />
                      <span>
                        {item.quantity}x {item.dish_name}
                      </span>
                    </div>
                  ))}
                </div>

                {!isCancelled ? (
                  <>
                  <div className="flex items-center gap-2 text-[13px] font-semibold text-[#172033]">
                    <Clock3 className="h-4 w-4 text-[#F97316]" /> Estimated delivery in {order.eta_minutes} min
                  </div>
                  <ol aria-label={`Delivery progress: ${order.status.replace(/_/g, " ").toLowerCase()}`} className="grid grid-cols-5 gap-1 pt-1">
                    {STAGES.map((stage, idx) => {
                      const done = idx <= currentIdx;
                      return (
                        <li key={stage} className="flex min-w-0 flex-col items-center text-center">
                          <div
                            className={`mb-1.5 flex h-6 w-6 items-center justify-center rounded-full ${
                              idx === currentIdx ? "bg-[#F97316] text-white" : done ? "bg-emerald-100 text-emerald-800" : "bg-slate-100 text-slate-400"
                            }`}
                          >
                            {done ? <Check className="h-3.5 w-3.5" /> : idx + 1}
                          </div>
                          <span className={`text-[9px] leading-tight sm:text-[10px] ${done ? "font-semibold text-slate-800" : "text-slate-500"}`}>
                            {STAGE_LABELS[idx]}
                          </span>
                        </li>
                      );
                    })}
                  </ol>
                  </>
                ) : (
                  <div className="flex items-center gap-1.5 text-[14px] font-medium text-red-700">
                    <XCircle className="w-4 h-4" /> Order cancelled
                  </div>
                )}

                {!isCancelled && order.status !== "DELIVERED" && (
                  <div className="flex justify-end pt-1">
                    <button
                      type="button"
                      onClick={() => cancel(order.id)}
                      disabled={cancellingId === order.id}
                      className="min-h-10 rounded-lg px-2.5 py-1 text-[13px] font-semibold text-red-700 transition hover:bg-red-50 hover:text-red-900 disabled:opacity-60"
                    >
                      {cancellingId === order.id ? "Cancelling…" : "Cancel order"}
                    </button>
                  </div>
                )}
              </article>
            );
          })}
        </div>
      )}
    </div>
  );
};
