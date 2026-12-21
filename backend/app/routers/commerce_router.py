from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app import commerce
from app.auth import get_current_user
from app.database import get_db
from app.models import User
from app.schemas import (
    CartItemAdd,
    CartItemUpdate,
    CartOut,
    OrderOut,
    OrderPlaceRequest,
    OrderPreviewOut,
    RestaurantOut,
)

router = APIRouter(prefix="/api", tags=["commerce"])


def _handle_error(exc: commerce.CommerceError):
    raise HTTPException(status_code=exc.status_code, detail=exc.message)


@router.get("/restaurants", response_model=List[RestaurantOut])
def search_restaurants(
    city: Optional[str] = Query(default=None),
    cuisine: Optional[str] = Query(default=None),
    veg_only: Optional[bool] = Query(default=None),
    max_price_band: Optional[int] = Query(default=None, ge=1, le=4),
    min_rating: Optional[float] = Query(default=None, ge=0, le=5),
    max_eta_minutes: Optional[int] = Query(default=None, ge=1),
    query: Optional[str] = Query(default=None),
    include_closed: bool = Query(default=False),
    limit: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return commerce.search_restaurants(
        db=db,
        user=current_user,
        city=city,
        cuisine=cuisine,
        veg_only=veg_only,
        max_price_band=max_price_band,
        min_rating=min_rating,
        max_eta_minutes=max_eta_minutes,
        query=query,
        include_closed=include_closed,
        limit=limit,
    )


@router.get("/restaurants/{restaurant_id}/menu")
def get_menu(
    restaurant_id: str,
    safe_only: bool = Query(default=False),
    max_price: Optional[int] = Query(default=None, ge=1),
    max_spice: Optional[int] = Query(default=None, ge=1, le=5),
    query: Optional[str] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        return commerce.get_menu(
            db=db,
            user=current_user,
            restaurant_id=restaurant_id,
            safe_only=safe_only,
            max_price=max_price,
            max_spice=max_spice,
            query=query,
        )
    except commerce.CommerceError as e:
        _handle_error(e)


@router.get("/cart", response_model=CartOut)
def view_cart(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return commerce.view_cart(db, current_user)


@router.post("/cart/items", response_model=CartOut)
def add_to_cart(
    payload: CartItemAdd,
    replace_cart: bool = Query(default=False),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        return commerce.add_to_cart(
            db, current_user, payload.dish_id, payload.quantity, replace_cart=replace_cart
        )
    except commerce.CommerceError as e:
        _handle_error(e)


@router.put("/cart/items/{dish_id}", response_model=CartOut)
def update_cart_item(
    dish_id: str,
    payload: CartItemUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        return commerce.update_cart_item(db, current_user, dish_id, payload.quantity)
    except commerce.CommerceError as e:
        _handle_error(e)


@router.delete("/cart/items/{dish_id}", response_model=CartOut)
def remove_cart_item(
    dish_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        return commerce.remove_from_cart(db, current_user, dish_id)
    except commerce.CommerceError as e:
        _handle_error(e)


@router.delete("/cart", response_model=CartOut)
def clear_cart(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return commerce.clear_cart(db, current_user)


@router.post("/orders/preview", response_model=OrderPreviewOut)
def preview_order(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        return commerce.preview_order(db, current_user)
    except commerce.CommerceError as e:
        _handle_error(e)


@router.post("/orders", response_model=OrderOut)
def place_order(
    payload: OrderPlaceRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        return commerce.place_order(
            db,
            current_user,
            confirmation_id=payload.confirmation_id,
            confirm_high_value=payload.confirm_high_value,
            confirm_over_budget=payload.confirm_over_budget,
        )
    except commerce.CommerceError as e:
        _handle_error(e)


@router.get("/orders", response_model=List[OrderOut])
def list_orders(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return commerce.list_orders(db, current_user)


@router.get("/orders/{order_id}", response_model=OrderOut)
def track_order(
    order_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        return commerce.track_order(db, current_user, order_id)
    except commerce.CommerceError as e:
        _handle_error(e)


@router.post("/orders/{order_id}/cancel", response_model=OrderOut)
def cancel_order(
    order_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        return commerce.cancel_order(db, current_user, order_id)
    except commerce.CommerceError as e:
        _handle_error(e)
