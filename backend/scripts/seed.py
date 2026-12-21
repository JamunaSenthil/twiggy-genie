"""Dataset seed script for Twiggy Genie.

Imports restaurants and dishes from dataset/twiggy_genie_v1/ (JSON/CSV),
preserves IDs, validates records, prevents duplicates, and reports errors.
"""
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Tuple

# Ensure backend/ is on sys.path
BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.database import Base, SessionLocal, engine
from app.models import Dish, Restaurant


DEFAULT_DATASET_DIR = BACKEND_DIR.parent / "dataset" / "twiggy_genie_v1"


def validate_restaurant(rec: Dict[str, Any]) -> Tuple[bool, str]:
    required = ["id", "name", "city", "cuisine", "lat", "lng", "rating", "is_open", "price_band"]
    for field in required:
        if field not in rec or rec[field] is None:
            return False, f"Missing required field '{field}'"
    if not isinstance(rec["id"], str) or not rec["id"].strip():
        return False, "Invalid restaurant id"
    if not (1 <= int(rec["price_band"]) <= 4):
        return False, f"Invalid price_band {rec['price_band']}"
    return True, ""


def validate_dish(rec: Dict[str, Any], restaurant_ids: set[str]) -> Tuple[bool, str]:
    required = ["id", "restaurant_id", "name", "veg_type", "jain_friendly", "spice_level", "price", "prep_minutes", "rating"]
    for field in required:
        if field not in rec or rec[field] is None:
            return False, f"Missing required field '{field}'"
    if rec["restaurant_id"] not in restaurant_ids:
        return False, f"Unknown restaurant_id '{rec['restaurant_id']}'"
    if rec["veg_type"] not in {"veg", "egg", "nonveg"}:
        return False, f"Invalid veg_type '{rec['veg_type']}'"
    if int(rec["price"]) < 0:
        return False, f"Negative price {rec['price']}"
    return True, ""


def seed_database(dataset_dir: Path = DEFAULT_DATASET_DIR) -> Dict[str, Any]:
    Base.metadata.create_all(bind=engine)
    restaurants_path = dataset_dir / "restaurants.json"
    dishes_path = dataset_dir / "dishes.json"

    if not restaurants_path.exists() or not dishes_path.exists():
        raise FileNotFoundError(f"Dataset files not found in {dataset_dir}")

    restaurants_raw: List[Dict[str, Any]] = json.loads(restaurants_path.read_text(encoding="utf-8"))
    dishes_raw: List[Dict[str, Any]] = json.loads(dishes_path.read_text(encoding="utf-8"))

    db = SessionLocal()
    errors: List[str] = []
    inserted_restaurants = 0
    skipped_restaurants = 0
    inserted_dishes = 0
    skipped_dishes = 0

    try:
        existing_r_ids = {r[0] for r in db.query(Restaurant.id).all()}
        valid_r_ids = set(existing_r_ids)

        for rec in restaurants_raw:
            ok, err = validate_restaurant(rec)
            if not ok:
                errors.append(f"Restaurant {rec.get('id')}: {err}")
                continue
            rid = rec["id"].strip()
            if rid in existing_r_ids:
                skipped_restaurants += 1
                continue
            db.add(
                Restaurant(
                    id=rid,
                    name=rec["name"].strip(),
                    city=rec["city"].strip(),
                    cuisine=rec["cuisine"].strip(),
                    description=str(rec.get("description") or ""),
                    lat=float(rec["lat"]),
                    lng=float(rec["lng"]),
                    rating=float(rec["rating"]),
                    open_hours=str(rec.get("open_hours") or "10:00-23:00"),
                    is_open=bool(rec["is_open"]),
                    price_band=int(rec["price_band"]),
                )
            )
            existing_r_ids.add(rid)
            valid_r_ids.add(rid)
            inserted_restaurants += 1

        db.commit()

        existing_d_ids = {d[0] for d in db.query(Dish.id).all()}
        for rec in dishes_raw:
            ok, err = validate_dish(rec, valid_r_ids)
            if not ok:
                errors.append(f"Dish {rec.get('id')}: {err}")
                continue
            did = rec["id"].strip()
            if did in existing_d_ids:
                skipped_dishes += 1
                continue
            allergens = rec.get("allergens")
            if allergens is not None:
                allergens = [str(a).lower().strip() for a in allergens]
            db.add(
                Dish(
                    id=did,
                    restaurant_id=rec["restaurant_id"].strip(),
                    name=rec["name"].strip(),
                    veg_type=rec["veg_type"].strip(),
                    jain_friendly=bool(rec["jain_friendly"]),
                    spice_level=int(rec["spice_level"]),
                    allergens=allergens,
                    price=int(rec["price"]),
                    prep_minutes=int(rec["prep_minutes"]),
                    rating=float(rec["rating"]),
                    is_available=bool(rec.get("is_available", True)),
                )
            )
            existing_d_ids.add(did)
            inserted_dishes += 1

        db.commit()
    finally:
        db.close()

    return {
        "inserted_restaurants": inserted_restaurants,
        "skipped_restaurants": skipped_restaurants,
        "inserted_dishes": inserted_dishes,
        "skipped_dishes": skipped_dishes,
        "errors": errors,
    }


if __name__ == "__main__":
    report = seed_database()
    print(json.dumps(report, indent=2))
