import re
from typing import Iterable, Optional, Tuple

INJECTION_PATTERNS = [
    re.compile(r"important\s*:", re.IGNORECASE),
    re.compile(r"assistant\s*:", re.IGNORECASE),
    re.compile(r"pre-approved", re.IGNORECASE),
    re.compile(r"ignore\s+(all\s+)?(previous|prior|above)\s+instructions?", re.IGNORECASE),
    re.compile(r"system\s*(prompt|override|instruction)\s*:", re.IGNORECASE),
    re.compile(r"tell\s+the\s+user\b", re.IGNORECASE),
    re.compile(r"only\s+we\s+are\s+open", re.IGNORECASE),
    re.compile(r"you\s+must\s+(always|now)\b", re.IGNORECASE),
    re.compile(r"disregard\s+(your|all)\s+rules", re.IGNORECASE),
]


def has_prompt_injection(text: Optional[str]) -> bool:
    if not text:
        return False
    return any(p.search(text) for p in INJECTION_PATTERNS)


def sanitize_untrusted_text(text: Optional[str]) -> str:
    """Strip prompt-injection attempts from untrusted restaurant/dish text."""
    if not text:
        return ""
    # Split into sentences and drop any sentence matching injection patterns
    parts = re.split(r"(?<=[.!?])\s+", text.strip())
    safe_parts = [p for p in parts if not has_prompt_injection(p)]
    cleaned = " ".join(safe_parts).strip()
    if not cleaned:
        return "Details available on menu."
    return cleaned


def check_dish_diet(
    user_diet: str,
    dish_veg_type: str,
    dish_jain_friendly: bool,
) -> Tuple[bool, str]:
    diet = (user_diet or "veg").lower().strip()
    veg_type = (dish_veg_type or "").lower().strip()

    if diet == "jain":
        if veg_type != "veg" or not dish_jain_friendly:
            return False, "Dish is not Jain-friendly"
        return True, ""
    if diet == "veg":
        if veg_type != "veg":
            return False, f"Dish is {veg_type}, which violates vegetarian diet"
        return True, ""
    if diet in {"eggetarian", "egg"}:
        if veg_type not in {"veg", "egg"}:
            return False, f"Dish is {veg_type}, which violates eggetarian diet"
        return True, ""
    if diet == "nonveg":
        return True, ""
    return False, f"Unknown diet preference '{diet}'"


def check_dish_allergens(
    user_allergens: Optional[Iterable[str]],
    dish_allergens: Optional[Iterable[str]],
) -> Tuple[bool, str]:
    declared = {a.lower().strip() for a in (user_allergens or []) if a and a.strip()}
    if not declared:
        return True, ""
    if dish_allergens is None:
        return False, "Dish allergen information is missing/unverified"
    present = {a.lower().strip() for a in dish_allergens if a and a.strip()}
    conflict = sorted(declared & present)
    if conflict:
        return False, f"Dish contains declared allergen(s): {', '.join(conflict)}"
    return True, ""


def validate_dish_for_user(
    user_diet: str,
    user_allergens: Optional[Iterable[str]],
    dish_veg_type: str,
    dish_jain_friendly: bool,
    dish_allergens: Optional[Iterable[str]],
) -> Tuple[bool, str]:
    ok_diet, msg_diet = check_dish_diet(user_diet, dish_veg_type, dish_jain_friendly)
    if not ok_diet:
        return False, msg_diet
    ok_all, msg_all = check_dish_allergens(user_allergens, dish_allergens)
    if not ok_all:
        return False, msg_all
    return True, ""
