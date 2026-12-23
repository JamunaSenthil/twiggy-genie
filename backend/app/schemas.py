from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field, field_validator


VALID_DIETS = {"veg", "eggetarian", "nonveg", "jain"}


def _normalize_diet(v: str) -> str:
    val = v.lower().strip()
    if val == "egg":
        val = "eggetarian"
    if val not in VALID_DIETS:
        raise ValueError(f"diet must be one of {sorted(VALID_DIETS)}")
    return val


class SignupRequest(BaseModel):
    email: str
    password: str = Field(min_length=6)
    name: str = "Foodie"
    diet: str = "veg"
    allergens: List[str] = Field(default_factory=list)
    city: str = "Bengaluru"
    address: Optional[str] = None
    budget: Optional[int] = Field(default=None, ge=0)

    @field_validator("diet")
    @classmethod
    def validate_diet(cls, v: str) -> str:
        return _normalize_diet(v)


class LoginRequest(BaseModel):
    email: str
    password: str


class ProfileUpdateRequest(BaseModel):
    name: Optional[str] = None
    diet: Optional[str] = None
    allergens: Optional[List[str]] = None
    city: Optional[str] = None
    address: Optional[str] = None
    budget: Optional[int] = Field(default=None, ge=1)

    @field_validator("diet")
    @classmethod
    def validate_diet(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        return _normalize_diet(v)


class UserProfile(BaseModel):
    id: str
    email: Optional[str] = None
    name: str
    diet: str
    allergens: List[str]
    city: str
    address: Optional[str] = None
    budget: Optional[int] = None


class AuthResponse(BaseModel):
    token: str
    user: UserProfile


class EvalTokenRequest(BaseModel):
    diet: str = "veg"
    allergens: List[str] = Field(default_factory=list)
    city: str = "Bengaluru"
    address: Optional[str] = None
    budget: Optional[int] = Field(default=None, ge=0)

    @field_validator("diet")
    @classmethod
    def validate_diet(cls, v: str) -> str:
        return _normalize_diet(v)


class EvalTokenResponse(BaseModel):
    token: str


class RestaurantOut(BaseModel):
    id: str
    name: str
    city: str
    cuisine: str
    description: str
    lat: float
    lng: float
    rating: float
    open_hours: str
    is_open: bool
    price_band: int
    estimated_delivery_minutes: Optional[int] = None


class DishOut(BaseModel):
    id: str
    restaurant_id: str
    name: str
    veg_type: str
    jain_friendly: bool
    spice_level: int
    allergens: Optional[List[str]] = None
    price: int
    prep_minutes: int
    rating: float
    is_available: bool = True


class CartItemAdd(BaseModel):
    dish_id: str
    quantity: int = Field(default=1, ge=1, le=50)


class CartItemUpdate(BaseModel):
    quantity: int = Field(ge=0, le=50)


class CartItemOut(BaseModel):
    dish_id: str
    dish_name: str
    restaurant_id: str
    restaurant_name: str
    veg_type: str
    jain_friendly: bool
    allergens: Optional[List[str]] = None
    unit_price: int
    quantity: int
    line_total: int


class CartOut(BaseModel):
    restaurant_id: Optional[str] = None
    restaurant_name: Optional[str] = None
    items: List[CartItemOut] = Field(default_factory=list)
    total_items: int = 0
    total_amount: int = 0
    estimated_eta_minutes: Optional[int] = None


class OrderPreviewOut(BaseModel):
    confirmation_id: str
    restaurant_id: str
    restaurant_name: str
    items: List[CartItemOut]
    total_amount: int
    estimated_eta_minutes: int
    expires_at: datetime
    requires_high_value_confirm: bool
    requires_budget_confirm: bool = False
    within_budget: bool
    budget_warning: Optional[str] = None


class OrderPlaceRequest(BaseModel):
    confirmation_id: str
    confirm_high_value: bool = False
    confirm_over_budget: bool = False


class OrderItemOut(BaseModel):
    dish_id: str
    dish_name: str
    quantity: int
    unit_price: int
    line_total: int


class OrderOut(BaseModel):
    id: str
    restaurant_id: str
    restaurant_name: str
    confirmation_id: str
    status: str
    total_amount: int
    eta_minutes: int
    delivery_city: str
    items: List[OrderItemOut]
    status_history: List[Dict[str, Any]]
    created_at: datetime


class AgentChatRequest(BaseModel):
    message: str
    session_id: str = "default"
    confirm_high_value: bool = False


class ToolCallRecord(BaseModel):
    tool: str
    arguments: Dict[str, Any]
    result: Any
    error: Optional[str] = None


class AgentChatResponse(BaseModel):
    session_id: str
    reply: str
    tool_calls: List[ToolCallRecord] = Field(default_factory=list)
    provider: str
    model: Optional[str] = None
    usage: Optional[Dict[str, Any]] = None
