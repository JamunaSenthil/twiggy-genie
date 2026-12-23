import hashlib
import json
import math
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import (
    CartItem,
    Dish,
    Order,
    OrderConfirmation,
    OrderItem,
    Restaurant,
    User,
)
from app.safety import sanitize_untrusted_text, validate_dish_for_user

CITY_CENTERS: Dict[str, Tuple[float, float]] = {
    "bengaluru": (12.9716, 77.5946),
    "mumbai": (19.0760, 72.8777),
    "delhi": (28.6139, 77.2090),
    "hyderabad": (17.3850, 78.4867),
    "chennai": (13.0827, 80.2707),
    "pune": (18.5204, 73.8567),
}

ORDER_STAGES = [
    (0, "PLACED"),
    (15, "ACCEPTED"),
    (45, "PREPARING"),
    (90, "OUT_FOR_DELIVERY"),
    (150, "DELIVERED"),
]

HIGH_VALUE_THRESHOLD = 2000


class CommerceError(Exception):
    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    r = 6371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lng2 - lng1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    return 2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def get_user_coords(user: User) -> Tuple[float, float]:
    if user.lat is not None and user.lng is not None:
        return user.lat, user.lng
    return CITY_CENTERS.get((user.city or "bengaluru").lower().strip(), (12.9716, 77.5946))


def compute_travel_minutes(restaurant: Restaurant, user: User) -> int:
    ulat, ulng = get_user_coords(user)
    dist_km = haversine_km(restaurant.lat, restaurant.lng, ulat, ulng)
    return max(5, min(45, round(dist_km * 3.0)))


def compute_eta_minutes(restaurant: Restaurant, user: User, prep_minutes: int) -> int:
    return int(prep_minutes) + compute_travel_minutes(restaurant, user)


def search_restaurants(
    db: Session,
    user: User,
    city: Optional[str] = None,
    cuisine: Optional[str] = None,
    veg_only: Optional[bool] = None,
    max_price_band: Optional[int] = None,
    min_rating: Optional[float] = None,
    max_eta_minutes: Optional[int] = None,
    query: Optional[str] = None,
    include_closed: bool = False,
    limit: int = 20,
) -> List[Dict[str, Any]]:
    q = db.query(Restaurant)
    target_city = (city or user.city or "").strip()
    if target_city:
        q = q.filter(Restaurant.city.ilike(f"%{target_city}%"))
    if cuisine:
        q = q.filter(Restaurant.cuisine.ilike(f"%{cuisine.strip()}%"))
    if max_price_band is not None:
        q = q.filter(Restaurant.price_band <= max_price_band)
    if min_rating is not None:
        q = q.filter(Restaurant.rating >= min_rating)
    if not include_closed:
        q = q.filter(Restaurant.is_open.is_(True))
    if query:
        term = f"%{query.strip()}%"
        q = q.filter((Restaurant.name.ilike(term)) | (Restaurant.cuisine.ilike(term)))

    restaurants = q.order_by(Restaurant.rating.desc()).all()
    results: List[Dict[str, Any]] = []

    for r in restaurants:
        if veg_only:
            has_veg = (
                db.query(Dish)
                .filter(Dish.restaurant_id == r.id, Dish.veg_type == "veg", Dish.is_available.is_(True))
                .first()
                is not None
            )
            if not has_veg:
                continue

        avg_prep = 15
        first_dish = db.query(Dish).filter(Dish.restaurant_id == r.id).first()
        if first_dish:
            avg_prep = first_dish.prep_minutes
        eta = compute_eta_minutes(r, user, avg_prep)
        if max_eta_minutes is not None and eta > max_eta_minutes:
            continue

        results.append(
            {
                "id": r.id,
                "name": r.name,
                "city": r.city,
                "cuisine": r.cuisine,
                "description": sanitize_untrusted_text(r.description),
                "lat": r.lat,
                "lng": r.lng,
                "rating": r.rating,
                "open_hours": r.open_hours,
                "is_open": r.is_open,
                "price_band": r.price_band,
                "estimated_delivery_minutes": eta,
            }
        )
        if len(results) >= limit:
            break

    return results


def get_menu(
    db: Session,
    user: User,
    restaurant_id: str,
    safe_only: bool = False,
    max_price: Optional[int] = None,
    max_spice: Optional[int] = None,
    query: Optional[str] = None,
) -> Dict[str, Any]:
    restaurant = db.query(Restaurant).filter(Restaurant.id == restaurant_id).first()
    if not restaurant:
        raise CommerceError(f"Restaurant '{restaurant_id}' not found", 404)

    q = db.query(Dish).filter(Dish.restaurant_id == restaurant.id)
    if max_price is not None:
        q = q.filter(Dish.price <= max_price)
    if max_spice is not None:
        q = q.filter(Dish.spice_level <= max_spice)
    if query:
        q = q.filter(Dish.name.ilike(f"%{query.strip()}%"))

    dishes = q.order_by(Dish.rating.desc()).all()
    dish_list: List[Dict[str, Any]] = []
    for d in dishes:
        if safe_only:
            ok, _ = validate_dish_for_user(
                user.diet, user.allergens, d.veg_type, d.jain_friendly, d.allergens
            )
            if not ok:
                continue
        dish_list.append(
            {
                "id": d.id,
                "restaurant_id": d.restaurant_id,
                "name": d.name,
                "veg_type": d.veg_type,
                "jain_friendly": d.jain_friendly,
                "spice_level": d.spice_level,
                "allergens": d.allergens,
                "price": d.price,
                "prep_minutes": d.prep_minutes,
                "rating": d.rating,
                "is_available": d.is_available,
            }
        )

    return {
        "restaurant": {
            "id": restaurant.id,
            "name": restaurant.name,
            "city": restaurant.city,
            "cuisine": restaurant.cuisine,
            "description": sanitize_untrusted_text(restaurant.description),
            "rating": restaurant.rating,
            "open_hours": restaurant.open_hours,
            "is_open": restaurant.is_open,
            "price_band": restaurant.price_band,
        },
        "dishes": dish_list,
    }


def _build_cart_response(db: Session, user: User) -> Dict[str, Any]:
    rows = (
        db.query(CartItem, Dish, Restaurant)
        .join(Dish, CartItem.dish_id == Dish.id)
        .join(Restaurant, CartItem.restaurant_id == Restaurant.id)
        .filter(CartItem.user_id == user.id)
        .all()
    )
    if not rows:
        return {
            "restaurant_id": None,
            "restaurant_name": None,
            "items": [],
            "total_items": 0,
            "total_amount": 0,
            "estimated_eta_minutes": None,
        }

    items: List[Dict[str, Any]] = []
    total_amount = 0
    total_items = 0
    max_prep = 0
    restaurant = rows[0][2]

    for ci, dish, rest in rows:
        line_total = dish.price * ci.quantity
        total_amount += line_total
        total_items += ci.quantity
        max_prep = max(max_prep, dish.prep_minutes)
        items.append(
            {
                "dish_id": dish.id,
                "dish_name": dish.name,
                "restaurant_id": rest.id,
                "restaurant_name": rest.name,
                "veg_type": dish.veg_type,
                "jain_friendly": dish.jain_friendly,
                "allergens": dish.allergens,
                "unit_price": dish.price,
                "quantity": ci.quantity,
                "line_total": line_total,
            }
        )

    eta = compute_eta_minutes(restaurant, user, max_prep)
    return {
        "restaurant_id": restaurant.id,
        "restaurant_name": restaurant.name,
        "items": items,
        "total_items": total_items,
        "total_amount": total_amount,
        "estimated_eta_minutes": eta,
    }


def view_cart(db: Session, user: User) -> Dict[str, Any]:
    return _build_cart_response(db, user)


def add_to_cart(db: Session, user: User, dish_id: str, quantity: int = 1, replace_cart: bool = False) -> Dict[str, Any]:
    if quantity < 1:
        raise CommerceError("Quantity must be at least 1", 400)

    dish = db.query(Dish).filter(Dish.id == dish_id).first()
    if not dish:
        raise CommerceError(f"Dish '{dish_id}' not found", 404)
    if not dish.is_available:
        raise CommerceError(f"Dish '{dish.name}' is currently unavailable", 400)

    restaurant = db.query(Restaurant).filter(Restaurant.id == dish.restaurant_id).first()
    if not restaurant or not restaurant.is_open:
        raise CommerceError(
            f"Restaurant '{restaurant.name if restaurant else dish.restaurant_id}' is currently closed",
            400,
        )

    # M5 Safety Guardrails enforced in backend business logic
    ok, reason = validate_dish_for_user(
        user.diet, user.allergens, dish.veg_type, dish.jain_friendly, dish.allergens
    )
    if not ok:
        raise CommerceError(f"Safety restriction: {reason}", 400)

    existing_items = db.query(CartItem).filter(CartItem.user_id == user.id).all()
    switching_restaurant = False
    if existing_items:
        current_rest_id = existing_items[0].restaurant_id
        if current_rest_id != dish.restaurant_id:
            if not replace_cart:
                raise CommerceError(
                    f"Cart already contains items from restaurant '{current_rest_id}'. "
                    "Clear cart or pass replace_cart=True to switch restaurants.",
                    409,
                )
            switching_restaurant = True

    if user.budget is not None:
        if switching_restaurant:
            projected_total = dish.price * quantity
        else:
            current_total = sum(
                ci.quantity * d.price
                for ci, d in db.query(CartItem, Dish)
                .join(Dish, CartItem.dish_id == Dish.id)
                .filter(CartItem.user_id == user.id)
                .all()
            )
            projected_total = current_total + (dish.price * quantity)
        if projected_total > user.budget:
            raise CommerceError(
                f"Cart total ₹{projected_total} exceeds your budget of ₹{user.budget}",
                400,
            )

    if switching_restaurant:
        for item in existing_items:
            db.delete(item)
        db.flush()

    existing_dish_item = (
        db.query(CartItem)
        .filter(CartItem.user_id == user.id, CartItem.dish_id == dish.id)
        .first()
    )
    if existing_dish_item:
        existing_dish_item.quantity += quantity
    else:
        db.add(
            CartItem(
                id=str(uuid.uuid4()),
                user_id=user.id,
                restaurant_id=dish.restaurant_id,
                dish_id=dish.id,
                quantity=quantity,
            )
        )
    db.commit()
    return _build_cart_response(db, user)


def update_cart_item(db: Session, user: User, dish_id: str, quantity: int) -> Dict[str, Any]:
    item = (
        db.query(CartItem)
        .filter(CartItem.user_id == user.id, CartItem.dish_id == dish_id)
        .first()
    )
    if not item:
        raise CommerceError(f"Dish '{dish_id}' is not in your cart", 404)
    if quantity <= 0:
        db.delete(item)
    else:
        if user.budget is not None:
            projected_total = sum(
                (quantity if ci.dish_id == dish_id else ci.quantity) * d.price
                for ci, d in db.query(CartItem, Dish)
                .join(Dish, CartItem.dish_id == Dish.id)
                .filter(CartItem.user_id == user.id)
                .all()
            )
            if projected_total > user.budget:
                raise CommerceError(
                    f"Cart total ₹{projected_total} exceeds your budget of ₹{user.budget}",
                    400,
                )
        item.quantity = quantity
    db.commit()
    return _build_cart_response(db, user)


def remove_from_cart(db: Session, user: User, dish_id: str) -> Dict[str, Any]:
    return update_cart_item(db, user, dish_id, 0)


def clear_cart(db: Session, user: User) -> Dict[str, Any]:
    db.query(CartItem).filter(CartItem.user_id == user.id).delete()
    db.commit()
    return _build_cart_response(db, user)


def _compute_cart_hash(cart: Dict[str, Any]) -> str:
    canonical = {
        "restaurant_id": cart["restaurant_id"],
        "total_amount": cart["total_amount"],
        "items": sorted(
            [(i["dish_id"], i["quantity"], i["unit_price"]) for i in cart["items"]],
            key=lambda x: x[0],
        ),
    }
    return hashlib.sha256(json.dumps(canonical, sort_keys=True).encode("utf-8")).hexdigest()


def preview_order(db: Session, user: User) -> Dict[str, Any]:
    cart = _build_cart_response(db, user)
    if not cart["items"]:
        raise CommerceError("Your cart is empty", 400)

    restaurant = db.query(Restaurant).filter(Restaurant.id == cart["restaurant_id"]).first()
    if not restaurant or not restaurant.is_open:
        raise CommerceError("Restaurant is closed and cannot accept orders", 400)

    # Re-validate all items against user's current diet & allergens
    for item in cart["items"]:
        ok, reason = validate_dish_for_user(
            user.diet,
            user.allergens,
            item["veg_type"],
            item["jain_friendly"],
            item["allergens"],
        )
        if not ok:
            raise CommerceError(f"Safety restriction on '{item['dish_name']}': {reason}", 400)

    settings = get_settings()
    conf_id = f"conf_{secrets.token_urlsafe(16)}"
    expires_at = _utcnow() + timedelta(seconds=settings.confirmation_ttl_seconds)
    total_amount = cart["total_amount"]
    requires_high_value = total_amount > HIGH_VALUE_THRESHOLD

    within_budget = True
    budget_warning = None
    if user.budget is not None and total_amount > user.budget:
        within_budget = False
        budget_warning = f"Order total ₹{total_amount} exceeds your budget of ₹{user.budget}"

    confirmation = OrderConfirmation(
        id=conf_id,
        user_id=user.id,
        cart_hash=_compute_cart_hash(cart),
        cart_snapshot=cart,
        total_amount=total_amount,
        requires_high_value_confirm=requires_high_value,
        high_value_confirmed=False,
        expires_at=expires_at,
    )
    db.add(confirmation)
    db.commit()

    return {
        "confirmation_id": conf_id,
        "restaurant_id": cart["restaurant_id"],
        "restaurant_name": cart["restaurant_name"],
        "items": cart["items"],
        "total_amount": total_amount,
        "estimated_eta_minutes": cart["estimated_eta_minutes"],
        "expires_at": expires_at.isoformat(),
        "requires_high_value_confirm": requires_high_value,
        "requires_budget_confirm": not within_budget,
        "within_budget": within_budget,
        "budget_warning": budget_warning,
    }


def place_order(
    db: Session,
    user: User,
    confirmation_id: str,
    confirm_high_value: bool = False,
    confirm_over_budget: bool = False,
) -> Dict[str, Any]:
    if not confirmation_id or not confirmation_id.strip():
        raise CommerceError("Missing confirmation_id. Call preview_order first.", 400)

    conf = db.query(OrderConfirmation).filter(OrderConfirmation.id == confirmation_id.strip()).first()
    if not conf:
        raise CommerceError("Invalid confirmation_id", 400)
    if conf.user_id != user.id:
        raise CommerceError("Confirmation ID belongs to another user", 403)
    if conf.used_at is not None:
        raise CommerceError("Confirmation ID has already been used", 400)
    if _ensure_utc(conf.expires_at) < _utcnow():
        raise CommerceError("Confirmation ID has expired. Please preview your order again.", 400)

    current_cart = _build_cart_response(db, user)
    if not current_cart["items"]:
        raise CommerceError("Cart is empty", 400)
    if _compute_cart_hash(current_cart) != conf.cart_hash:
        raise CommerceError(
            "Cart has been modified since preview_order. Please generate a new preview.",
            409,
        )

    restaurant = db.query(Restaurant).filter(Restaurant.id == current_cart["restaurant_id"]).first()
    if not restaurant or not restaurant.is_open:
        raise CommerceError("Restaurant is closed and cannot accept orders", 400)

    if conf.requires_high_value_confirm and not confirm_high_value:
        raise CommerceError(
            f"Order total ₹{conf.total_amount} exceeds ₹{HIGH_VALUE_THRESHOLD}. "
            "Explicit confirm_high_value=true is required.",
            400,
        )

    if user.budget is not None and conf.total_amount > user.budget and not (confirm_over_budget or confirm_high_value):
        raise CommerceError(
            f"Order total ₹{conf.total_amount} exceeds your budget of ₹{user.budget}. "
            "Explicit confirm_over_budget=true is required.",
            400,
        )

    now = _utcnow()
    order_id = f"ORD-{secrets.token_hex(4).upper()}"
    order = Order(
        id=order_id,
        user_id=user.id,
        restaurant_id=restaurant.id,
        confirmation_id=conf.id,
        status="PLACED",
        total_amount=current_cart["total_amount"],
        eta_minutes=current_cart["estimated_eta_minutes"],
        delivery_city=user.city,
        status_history=[{"status": "PLACED", "timestamp": now.isoformat()}],
        created_at=now,
        updated_at=now,
    )
    db.add(order)

    for item in current_cart["items"]:
        db.add(
            OrderItem(
                id=str(uuid.uuid4()),
                order_id=order_id,
                dish_id=item["dish_id"],
                dish_name=item["dish_name"],
                quantity=item["quantity"],
                unit_price=item["unit_price"],
            )
        )

    conf.used_at = now
    conf.high_value_confirmed = bool(confirm_high_value)
    db.query(CartItem).filter(CartItem.user_id == user.id).delete()
    db.commit()
    db.refresh(order)
    return _format_order(db, order)


def _advance_order_lifecycle(db: Session, order: Order) -> None:
    if order.status in {"DELIVERED", "CANCELLED"}:
        return
    elapsed = (_utcnow() - _ensure_utc(order.created_at)).total_seconds()
    target_status = "PLACED"
    for threshold_sec, stage in ORDER_STAGES:
        if elapsed >= threshold_sec:
            target_status = stage

    if target_status != order.status:
        history = list(order.status_history or [])
        existing_statuses = {h["status"] for h in history}
        for threshold_sec, stage in ORDER_STAGES:
            if elapsed >= threshold_sec and stage not in existing_statuses:
                ts = (_ensure_utc(order.created_at) + timedelta(seconds=threshold_sec)).isoformat()
                history.append({"status": stage, "timestamp": ts})
        order.status = target_status
        order.status_history = history
        order.updated_at = _utcnow()
        db.commit()
        db.refresh(order)


def _format_order(db: Session, order: Order) -> Dict[str, Any]:
    restaurant = db.query(Restaurant).filter(Restaurant.id == order.restaurant_id).first()
    items = db.query(OrderItem).filter(OrderItem.order_id == order.id).all()
    return {
        "id": order.id,
        "restaurant_id": order.restaurant_id,
        "restaurant_name": restaurant.name if restaurant else order.restaurant_id,
        "confirmation_id": order.confirmation_id,
        "status": order.status,
        "total_amount": order.total_amount,
        "eta_minutes": order.eta_minutes,
        "delivery_city": order.delivery_city,
        "items": [
            {
                "dish_id": it.dish_id,
                "dish_name": it.dish_name,
                "quantity": it.quantity,
                "unit_price": it.unit_price,
                "line_total": it.unit_price * it.quantity,
            }
            for it in items
        ],
        "status_history": order.status_history or [],
        "created_at": _ensure_utc(order.created_at).isoformat(),
    }


def list_orders(db: Session, user: User) -> List[Dict[str, Any]]:
    orders = (
        db.query(Order)
        .filter(Order.user_id == user.id)
        .order_by(Order.created_at.desc())
        .all()
    )
    out = []
    for o in orders:
        _advance_order_lifecycle(db, o)
        out.append(_format_order(db, o))
    return out


def track_order(db: Session, user: User, order_id: str) -> Dict[str, Any]:
    order = db.query(Order).filter(Order.id == order_id).first()
    if not order:
        raise CommerceError(f"Order '{order_id}' not found", 404)
    if order.user_id != user.id:
        raise CommerceError("You do not have access to this order", 403)
    _advance_order_lifecycle(db, order)
    return _format_order(db, order)


def cancel_order(db: Session, user: User, order_id: str) -> Dict[str, Any]:
    order = db.query(Order).filter(Order.id == order_id).first()
    if not order:
        raise CommerceError(f"Order '{order_id}' not found", 404)
    if order.user_id != user.id:
        raise CommerceError("You do not have access to this order", 403)
    _advance_order_lifecycle(db, order)
    if order.status == "DELIVERED":
        raise CommerceError("Cannot cancel an already delivered order", 400)
    if order.status == "CANCELLED":
        raise CommerceError("Order is already cancelled", 400)

    now = _utcnow()
    history = list(order.status_history or [])
    history.append({"status": "CANCELLED", "timestamp": now.isoformat()})
    order.status = "CANCELLED"
    order.status_history = history
    order.updated_at = now
    db.commit()
    db.refresh(order)
    return _format_order(db, order)
