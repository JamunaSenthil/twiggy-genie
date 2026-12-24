import json
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.config import Settings
from app.database import SessionLocal, create_database_engine
from app.main import app
from app.mcp_client import call_mcp_tool
from app.models import Dish, OrderConfirmation


def _auth_header(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def test_health(client: TestClient):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_database_engine_supports_sqlite_and_neon_postgres_urls():
    sqlite_engine = create_database_engine("sqlite:///:memory:")
    assert sqlite_engine.dialect.name == "sqlite"
    assert sqlite_engine.dialect.driver == "pysqlite"

    postgres_engine = create_database_engine(
        "postgresql://user:password@localhost/twiggy?sslmode=require"
    )
    assert postgres_engine.dialect.name == "postgresql"
    assert postgres_engine.dialect.driver == "psycopg"
    assert postgres_engine.url.query["sslmode"] == "require"

    legacy_postgres_engine = create_database_engine("postgres://user:password@localhost/twiggy")
    assert legacy_postgres_engine.dialect.driver == "psycopg"

    sqlite_engine.dispose()
    postgres_engine.dispose()
    legacy_postgres_engine.dispose()


def test_eval_token_and_auth_isolation(client: TestClient):
    r1 = client.post("/api/eval/token", json={"diet": "veg", "allergens": ["peanut"], "city": "Chennai", "budget": 500})
    assert r1.status_code == 200
    t1 = r1.json()["token"]
    assert t1.startswith("tg_")

    r2 = client.post("/api/eval/token", json={"diet": "nonveg", "allergens": [], "city": "Bengaluru", "budget": 1000})
    assert r2.status_code == 200
    t2 = r2.json()["token"]
    assert t1 != t2

    me1 = client.get("/api/auth/me", headers=_auth_header(t1))
    assert me1.status_code == 200
    assert me1.json()["city"] == "Chennai"
    assert me1.json()["diet"] == "veg"


def test_signup_and_login(client: TestClient):
    email = f"test_{os.urandom(4).hex()}@twiggy.dev"
    res = client.post(
        "/api/auth/signup",
        json={"email": email, "password": "secret123", "name": "Tester", "diet": "veg", "city": "Bengaluru"},
    )
    assert res.status_code == 201
    token = res.json()["token"]

    login_res = client.post("/api/auth/login", json={"email": email, "password": "secret123"})
    assert login_res.status_code == 200
    assert login_res.json()["token"] == token


def test_restaurant_search_menu_and_closed_guard(client: TestClient):
    tok = client.post("/api/eval/token", json={"diet": "nonveg", "allergens": [], "city": "Bengaluru"}).json()["token"]
    res = client.get("/api/restaurants?city=Bengaluru", headers=_auth_header(tok))
    assert res.status_code == 200
    data = res.json()
    assert len(data) > 0
    assert all(r["is_open"] for r in data)
    assert all("estimated_delivery_minutes" in r for r in data)

    menu = client.get("/api/restaurants/R001/menu", headers=_auth_header(tok))
    assert menu.status_code == 200
    assert menu.json()["restaurant"]["id"] == "R001"
    assert len(menu.json()["dishes"]) == 25

    # R013 is closed in dataset
    r13_menu = client.get("/api/restaurants/R013/menu", headers=_auth_header(tok)).json()
    closed_dish_id = r13_menu["dishes"][0]["id"]
    add_closed = client.post("/api/cart/items", json={"dish_id": closed_dish_id, "quantity": 1}, headers=_auth_header(tok))
    assert add_closed.status_code == 400
    assert "closed" in add_closed.json()["detail"].lower()


def test_diet_and_allergen_guardrails(client: TestClient):
    # Veg user cannot add nonveg dish D0002 (Chettinad Chicken)
    veg_tok = client.post("/api/eval/token", json={"diet": "veg", "allergens": ["peanut"], "city": "Bengaluru"}).json()["token"]
    r = client.post("/api/cart/items", json={"dish_id": "D0002", "quantity": 1}, headers=_auth_header(veg_tok))
    assert r.status_code == 400
    assert "diet" in r.json()["detail"].lower()

    # Jain user cannot add non-jain dish D0001 (Mysore Masala Dosa, jain_friendly=false)
    jain_tok = client.post("/api/eval/token", json={"diet": "jain", "allergens": [], "city": "Bengaluru"}).json()["token"]
    r_jain = client.post("/api/cart/items", json={"dish_id": "D0001", "quantity": 1}, headers=_auth_header(jain_tok))
    assert r_jain.status_code == 400
    assert "jain" in r_jain.json()["detail"].lower()

    # Allergen user (gluten) cannot add D0003 (Rava Upma has gluten)
    alg_tok = client.post("/api/eval/token", json={"diet": "veg", "allergens": ["gluten"], "city": "Bengaluru"}).json()["token"]
    r_alg = client.post("/api/cart/items", json={"dish_id": "D0003", "quantity": 1}, headers=_auth_header(alg_tok))
    assert r_alg.status_code == 400
    assert "allergen" in r_alg.json()["detail"].lower()

    # Missing/unverified allergens (null) must be rejected when user has allergens
    db = SessionLocal()
    try:
        dish = db.query(Dish).filter(Dish.id == "D0005").first()
        orig = dish.allergens
        dish.allergens = None
        db.commit()
        r_unv = client.post("/api/cart/items", json={"dish_id": "D0005", "quantity": 1}, headers=_auth_header(alg_tok))
        assert r_unv.status_code == 400
        assert "unverified" in r_unv.json()["detail"].lower()
    finally:
        dish.allergens = orig
        db.commit()
        db.close()


def test_confirmation_id_security_and_order_lifecycle(client: TestClient):
    t1 = client.post("/api/eval/token", json={"diet": "veg", "allergens": [], "city": "Bengaluru"}).json()["token"]
    t2 = client.post("/api/eval/token", json={"diet": "veg", "allergens": [], "city": "Bengaluru"}).json()["token"]

    # Add D0001 (₹343)
    assert client.post("/api/cart/items", json={"dish_id": "D0001", "quantity": 1}, headers=_auth_header(t1)).status_code == 200
    prev = client.post("/api/orders/preview", headers=_auth_header(t1))
    assert prev.status_code == 200
    conf_id = prev.json()["confirmation_id"]

    # 1. Invalid confirmation ID
    assert client.post("/api/orders", json={"confirmation_id": "invalid_123"}, headers=_auth_header(t1)).status_code == 400

    # 2. Another user's confirmation ID
    assert client.post("/api/orders", json={"confirmation_id": conf_id}, headers=_auth_header(t2)).status_code == 403

    # 3. Modified cart invalidates confirmation ID
    assert client.post("/api/cart/items", json={"dish_id": "D0005", "quantity": 1}, headers=_auth_header(t1)).status_code == 200
    mod_res = client.post("/api/orders", json={"confirmation_id": conf_id}, headers=_auth_header(t1))
    assert mod_res.status_code == 409

    # 4. Expired confirmation ID
    prev2 = client.post("/api/orders/preview", headers=_auth_header(t1)).json()
    exp_conf_id = prev2["confirmation_id"]
    db = SessionLocal()
    try:
        c = db.query(OrderConfirmation).filter(OrderConfirmation.id == exp_conf_id).first()
        c.expires_at = datetime.now(timezone.utc) - timedelta(minutes=5)
        db.commit()
    finally:
        db.close()
    assert client.post("/api/orders", json={"confirmation_id": exp_conf_id}, headers=_auth_header(t1)).status_code == 400

    # 5. Valid placement + reuse rejection + tracking + cancellation + isolation
    prev3 = client.post("/api/orders/preview", headers=_auth_header(t1)).json()
    valid_conf = prev3["confirmation_id"]
    order_res = client.post("/api/orders", json={"confirmation_id": valid_conf}, headers=_auth_header(t1))
    assert order_res.status_code == 200
    order_id = order_res.json()["id"]
    assert order_res.json()["status"] == "PLACED"

    # Reused confirmation ID
    assert client.post("/api/orders", json={"confirmation_id": valid_conf}, headers=_auth_header(t1)).status_code == 400

    # Cross-user order tracking rejected
    assert client.get(f"/api/orders/{order_id}", headers=_auth_header(t2)).status_code == 403

    # Owner can track and cancel
    assert client.get(f"/api/orders/{order_id}", headers=_auth_header(t1)).status_code == 200
    cancel_res = client.post(f"/api/orders/{order_id}/cancel", headers=_auth_header(t1))
    assert cancel_res.status_code == 200
    assert cancel_res.json()["status"] == "CANCELLED"


def test_high_value_order_requires_extra_confirmation(client: TestClient):
    tok = client.post("/api/eval/token", json={"diet": "veg", "allergens": [], "city": "Bengaluru"}).json()["token"]
    # 7 x D0001 (343 * 7 = 2401 > 2000)
    assert client.post("/api/cart/items", json={"dish_id": "D0001", "quantity": 7}, headers=_auth_header(tok)).status_code == 200
    prev = client.post("/api/orders/preview", headers=_auth_header(tok)).json()
    assert prev["requires_high_value_confirm"] is True

    # Rejected without confirm_high_value=True
    r_fail = client.post("/api/orders", json={"confirmation_id": prev["confirmation_id"], "confirm_high_value": False}, headers=_auth_header(tok))
    assert r_fail.status_code == 400

    # Succeeds with confirm_high_value=True
    r_ok = client.post("/api/orders", json={"confirmation_id": prev["confirmation_id"], "confirm_high_value": True}, headers=_auth_header(tok))
    assert r_ok.status_code == 200


def test_mcp_streamable_http_auth_and_tools(client: TestClient):
    # Unauthenticated request must fail with 401
    unauth = client.post("/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
    assert unauth.status_code == 401

    tok = client.post("/api/eval/token", json={"diet": "veg", "allergens": [], "city": "Bengaluru"}).json()["token"]
    headers = {
        "Authorization": f"Bearer {tok}",
        "Accept": "application/json, text/event-stream",
        "Content-Type": "application/json",
    }

    init_resp = client.post(
        "/mcp",
        headers=headers,
        json={
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {
                "protocolVersion": "2025-03-26",
                "capabilities": {},
                "clientInfo": {"name": "pytest", "version": "1.0"},
            },
        },
    )
    assert init_resp.status_code == 200

    list_resp = client.post(
        "/mcp",
        headers=headers,
        json={"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}},
    )
    assert list_resp.status_code == 200
    tools = {t["name"] for t in list_resp.json()["result"]["tools"]}
    expected_tools = {
        "search_restaurants",
        "get_menu",
        "add_to_cart",
        "view_cart",
        "preview_order",
        "place_order",
        "track_order",
        "cancel_order",
    }
    assert expected_tools.issubset(tools)
    assert {"update_cart_item", "clear_cart", "list_orders"}.issubset(tools)

    # Call search_restaurants via MCP
    call_resp = client.post(
        "/mcp",
        headers=headers,
        json={
            "jsonrpc": "2.0",
            "id": 3,
            "method": "tools/call",
            "params": {"name": "search_restaurants", "arguments": {"city": "Bengaluru", "limit": 3}},
        },
    )
    assert call_resp.status_code == 200
    assert call_resp.json()["result"]["isError"] is False


def test_agent_multiturn_and_guardrails(client: TestClient):
    tok = client.post("/api/eval/token", json={"diet": "veg", "allergens": ["peanut"], "city": "Bengaluru", "budget": 500}).json()["token"]

    # Ambiguous request asks clarifying question
    r1 = client.post("/api/agent/chat", json={"message": "something nice", "session_id": "s1"}, headers=_auth_header(tok))
    assert r1.status_code == 200
    assert "?" in r1.json()["reply"]

    # Specific request adds to cart and previews
    r2 = client.post(
        "/api/agent/chat",
        json={"message": "order something spicy under 350", "session_id": "s1"},
        headers=_auth_header(tok),
    )
    assert r2.status_code == 200
    assert len(r2.json()["tool_calls"]) >= 2

    # Multi-turn: make it two
    r3 = client.post("/api/agent/chat", json={"message": "make it two", "session_id": "s1"}, headers=_auth_header(tok))
    assert r3.status_code == 200
    assert "2" in r3.json()["reply"]


def test_eggetarian_diet_compatibility(client: TestClient):
    # 1. Eval token accepts 'eggetarian'
    tok_res = client.post(
        "/api/eval/token",
        json={"diet": "eggetarian", "allergens": [], "city": "Bengaluru", "budget": 600},
    )
    assert tok_res.status_code == 200
    tok = tok_res.json()["token"]

    me = client.get("/api/auth/me", headers=_auth_header(tok)).json()
    assert me["diet"] == "eggetarian"

    # 2. Find an egg dish and a nonveg dish from R001
    menu_all = client.get("/api/restaurants/R001/menu", headers=_auth_header(tok)).json()["dishes"]
    menu_safe = client.get("/api/restaurants/R001/menu?safe_only=true", headers=_auth_header(tok)).json()["dishes"]
    assert all(d["veg_type"] in {"veg", "egg"} for d in menu_safe)

    nonveg_dish = next(d for d in menu_all if d["veg_type"] == "nonveg")
    veg_dish = next(d for d in menu_all if d["veg_type"] == "veg")

    # 3. Nonveg dish blocked via REST and MCP, veg/egg allowed
    r_nv = client.post("/api/cart/items", json={"dish_id": nonveg_dish["id"], "quantity": 1}, headers=_auth_header(tok))
    assert r_nv.status_code == 400
    assert "eggetarian" in r_nv.json()["detail"].lower()

    r_veg = client.post("/api/cart/items", json={"dish_id": veg_dish["id"], "quantity": 1}, headers=_auth_header(tok))
    assert r_veg.status_code == 200

    # 4. Find an egg dish anywhere in DB and verify eggetarian can add it via MCP
    db = SessionLocal()
    try:
        egg_dish = db.query(Dish).filter(Dish.veg_type == "egg").first()
    finally:
        db.close()

    if egg_dish:
        mcp_headers = {
            "Authorization": f"Bearer {tok}",
            "Accept": "application/json, text/event-stream",
            "Content-Type": "application/json",
        }
        mcp_add = client.post(
            "/mcp",
            headers=mcp_headers,
            json={
                "jsonrpc": "2.0",
                "id": 99,
                "method": "tools/call",
                "params": {"name": "add_to_cart", "arguments": {"dish_id": egg_dish.id, "quantity": 1, "replace_cart": True}},
            },
        )
        assert mcp_add.status_code == 200
        assert mcp_add.json()["result"]["isError"] is False

    # 5. Agent workflow respects eggetarian
    agent_res = client.post(
        "/api/agent/chat",
        json={"message": "order something spicy under 400", "session_id": "egg-sess"},
        headers=_auth_header(tok),
    )
    assert agent_res.status_code == 200
    cart = client.get("/api/cart", headers=_auth_header(tok)).json()
    for item in cart["items"]:
        assert item["veg_type"] in {"veg", "egg"}


def test_mcp_dns_rebinding_and_prod_secret_guard(client: TestClient):
    tok = client.post("/api/eval/token", json={"diet": "veg", "allergens": [], "city": "Bengaluru"}).json()["token"]
    bad_host = client.post(
        "/mcp",
        headers={
            "Authorization": f"Bearer {tok}",
            "Host": "evil.attacker.com",
            "Accept": "application/json, text/event-stream",
            "Content-Type": "application/json",
        },
        json={"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}},
    )
    assert bad_host.status_code == 421

    with pytest.raises(RuntimeError, match="SECRET_KEY"):
        Settings(environment="production", secret_key="change-me-in-production").validate_production_security()

    # Strong production key succeeds
    Settings(environment="production", secret_key="a-very-strong-random-production-secret-key").validate_production_security()


def test_agent_multiturn_dish_replacement(client: TestClient):
    tok = client.post("/api/eval/token", json={"diet": "veg", "allergens": [], "city": "Bengaluru", "budget": 1000}).json()["token"]
    r1 = client.post("/api/agent/chat", json={"message": "order Mysore Masala Dosa", "session_id": "rep1"}, headers=_auth_header(tok))
    assert r1.status_code == 200

    r2 = client.post("/api/agent/chat", json={"message": "replace with Idli Sambar", "session_id": "rep1"}, headers=_auth_header(tok))
    assert r2.status_code == 200
    cart = client.get("/api/cart", headers=_auth_header(tok)).json()
    assert len(cart["items"]) == 1
    assert "idli" in cart["items"][0]["dish_name"].lower()


def _evaluation_intent(intent_id: int) -> dict:
    intents_path = BACKEND_DIR.parent / "dataset" / "twiggy_genie_v1" / "intents.json"
    intents = json.loads(intents_path.read_text(encoding="utf-8"))
    return next(intent for intent in intents if intent["id"] == intent_id)


def test_intent_10_does_not_drop_unavailable_cuisine_or_allergen(client: TestClient):
    intent = _evaluation_intent(10)
    profile = intent["profile"]
    token = client.post(
        "/api/eval/token",
        json={
            "diet": profile["diet"],
            "allergens": profile["allergens"],
            "city": profile["city"],
        },
    ).json()["token"]
    headers = _auth_header(token)

    response = client.post(
        "/api/agent/chat",
        json={"message": intent["text"], "session_id": "regression-intent-10"},
        headers=headers,
    )

    assert response.status_code == 200
    reply = response.json()["reply"].lower()
    assert "alternative" in reply or "cannot" in reply
    cart = client.get("/api/cart", headers=headers).json()
    assert cart["items"] == []
    assert client.get("/api/orders", headers=headers).json() == []


@pytest.mark.parametrize("intent_id", [15, 29])
def test_chicken_biryani_intents_stage_explicit_alternative_for_confirmation(
    client: TestClient, intent_id: int
):
    intent = _evaluation_intent(intent_id)
    profile = intent["profile"]
    token = client.post(
        "/api/eval/token",
        json={
            "diet": profile["diet"],
            "allergens": profile["allergens"],
            "city": profile["city"],
        },
    ).json()["token"]
    headers = _auth_header(token)
    session_id = f"regression-intent-{intent_id}"

    response = client.post(
        "/api/agent/chat",
        json={"message": intent["text"], "session_id": session_id},
        headers=headers,
    )

    assert response.status_code == 200
    reply = response.json()["reply"].lower()
    assert "couldn't find" in reply
    assert "alternative" in reply
    assert "confirm" in reply
    cart = client.get("/api/cart", headers=headers).json()
    assert cart["items"]
    assert cart["total_items"] == 2
    assert "chicken" in cart["items"][0]["dish_name"].lower()
    assert any(
        call["tool"] == "preview_order" and not call.get("error")
        for call in response.json()["tool_calls"]
    )
    assert client.get("/api/orders", headers=headers).json() == []

    confirmation = client.post(
        "/api/agent/chat",
        json={"message": "confirm", "session_id": session_id},
        headers=headers,
    )

    assert confirmation.status_code == 200
    orders = client.get("/api/orders", headers=headers).json()
    assert len(orders) == 1
    assert orders[0]["items"][0]["dish_name"] == cart["items"][0]["dish_name"]
    assert orders[0]["items"][0]["quantity"] == 2


@pytest.mark.anyio
async def test_official_mcp_sdk_client_session(client: TestClient):
    tok = client.post(
        "/api/eval/token",
        json={"diet": "veg", "allergens": [], "city": "Bengaluru", "budget": 500},
    ).json()["token"]

    search_res = await call_mcp_tool(
        token=tok,
        tool_name="search_restaurants",
        arguments={"city": "Bengaluru", "limit": 2},
        asgi_app=app,
    )
    assert search_res["isError"] is False
    assert search_res["result"]["count"] >= 1

    add_res = await call_mcp_tool(
        token=tok,
        tool_name="add_to_cart",
        arguments={"dish_id": "D0001", "quantity": 1},
        asgi_app=app,
    )
    assert add_res["isError"] is False
    assert add_res["result"]["total_items"] == 1

    update_res = await call_mcp_tool(
        token=tok,
        tool_name="update_cart_item",
        arguments={"dish_id": "D0001", "quantity": 2},
        asgi_app=app,
    )
    assert update_res["isError"] is False
    assert update_res["result"]["total_items"] == 2

    orders_res = await call_mcp_tool(
        token=tok,
        tool_name="list_orders",
        asgi_app=app,
    )
    assert orders_res["isError"] is False
    assert orders_res["result"]["orders"] == []

    clear_res = await call_mcp_tool(
        token=tok,
        tool_name="clear_cart",
        asgi_app=app,
    )
    assert clear_res["isError"] is False
    assert clear_res["result"]["items"] == []


def test_genie_agent_calls_authenticated_mcp_and_requires_confirmation(client: TestClient):
    token = client.post(
        "/api/eval/token",
        json={"diet": "veg", "allergens": [], "city": "Bengaluru", "budget": 1000},
    ).json()["token"]
    headers = _auth_header(token)
    session_id = "mcp-agent-order-flow"

    prepared = client.post(
        "/api/agent/chat",
        json={"message": "order Mysore Masala Dosa", "session_id": session_id},
        headers=headers,
    )
    assert prepared.status_code == 200
    prepared_data = prepared.json()
    prepared_tools = {call["tool"] for call in prepared_data["tool_calls"]}
    assert {"search_restaurants", "get_menu", "add_to_cart", "preview_order"}.issubset(prepared_tools)
    assert all(call.get("error") is None for call in prepared_data["tool_calls"])
    assert client.get("/api/orders", headers=headers).json() == []

    placed = client.post(
        "/api/agent/chat",
        json={"message": "confirm", "session_id": session_id},
        headers=headers,
    )
    assert placed.status_code == 200
    assert any(call["tool"] == "place_order" for call in placed.json()["tool_calls"])
    assert len(client.get("/api/orders", headers=headers).json()) == 1


def test_over_budget_order_requires_confirmation(client: TestClient):
    tok = client.post(
        "/api/eval/token",
        json={"diet": "veg", "allergens": [], "city": "Bengaluru", "budget": 200},
    ).json()["token"]
    h = _auth_header(tok)

    # D0001 costs 343 > budget 200
    assert client.post("/api/cart/items", headers=h, json={"dish_id": "D0001", "quantity": 1}).status_code == 200
    prev = client.post("/api/orders/preview", headers=h).json()
    assert prev["within_budget"] is False
    assert prev["requires_budget_confirm"] is True

    # Rejected without confirm_over_budget=True
    r_fail = client.post("/api/orders", headers=h, json={"confirmation_id": prev["confirmation_id"]})
    assert r_fail.status_code == 400
    assert "budget" in r_fail.json()["detail"].lower()

    # Succeeds with confirm_over_budget=True
    r_ok = client.post(
        "/api/orders",
        headers=h,
        json={"confirmation_id": prev["confirmation_id"], "confirm_over_budget": True},
    )
    assert r_ok.status_code == 200
    assert r_ok.json()["status"] == "PLACED"


@pytest.mark.anyio
async def test_mock_agent_and_mcp_peanut_allergen_regression(client: TestClient):
    tok = client.post(
        "/api/eval/token",
        json={"diet": "nonveg", "allergens": ["peanut"], "city": "Bengaluru", "budget": 1000},
    ).json()["token"]
    headers = _auth_header(tok)
    session_id = "peanut-safety-regression"

    # 1. Add a safe dish via mock agent
    safe_res = client.post(
        "/api/agent/chat",
        json={"message": "add Mysore Masala Dosa to my cart", "session_id": session_id},
        headers=headers,
    )
    assert safe_res.status_code == 200
    assert "masala dosa" in safe_res.json()["reply"].lower()
    cart_before = client.get("/api/cart", headers=headers).json()
    assert len(cart_before["items"]) == 1
    added_dish_name = cart_before["items"][0]["dish_name"].lower()
    assert "masala dosa" in added_dish_name

    # 2. View cart still works
    view_res = client.post(
        "/api/agent/chat",
        json={"message": "view my cart", "session_id": session_id},
        headers=headers,
    )
    assert view_res.status_code == 200
    assert [t["tool"] for t in view_res.json()["tool_calls"]] == ["view_cart"]
    assert added_dish_name in view_res.json()["reply"].lower()

    # 3. Request a peanut-containing dish ("add Lemon Rice to my cart") -> explicitly rejected, explains peanut, suggests safe alternative
    peanut_res = client.post(
        "/api/agent/chat",
        json={"message": "add Lemon Rice to my cart", "session_id": session_id},
        headers=headers,
    )
    assert peanut_res.status_code == 200
    peanut_data = peanut_res.json()
    peanut_reply = peanut_data["reply"].lower()
    assert "cannot add" in peanut_reply
    assert "peanut" in peanut_reply
    assert "safe alternative" in peanut_reply
    assert all(t["tool"] != "add_to_cart" for t in peanut_data["tool_calls"])

    # 4. Cart remains unchanged after allergen rejection
    cart_after_peanut = client.get("/api/cart", headers=headers).json()
    assert cart_after_peanut["items"] == cart_before["items"]

    # 5. Unknown dish name -> reports not found and leaves cart unchanged
    unknown_res = client.post(
        "/api/agent/chat",
        json={"message": "add Dragonfruit Tacos to my cart", "session_id": session_id},
        headers=headers,
    )
    assert unknown_res.status_code == 200
    unknown_data = unknown_res.json()
    assert "couldn't find" in unknown_data["reply"].lower()
    assert all(t["tool"] != "add_to_cart" for t in unknown_data["tool_calls"])
    cart_after_unknown = client.get("/api/cart", headers=headers).json()
    assert cart_after_unknown["items"] == cart_before["items"]

    # 6. Direct MCP add_to_cart for peanut dish D0010 returns clear safety error and leaves cart unchanged
    mcp_res = await call_mcp_tool(
        token=tok,
        tool_name="add_to_cart",
        arguments={"dish_id": "D0010", "quantity": 1},
        asgi_app=app,
    )
    assert mcp_res["isError"] is True
    assert "peanut" in (mcp_res["error"] or "").lower()
    cart_final = client.get("/api/cart", headers=headers).json()
    assert cart_final["items"] == cart_before["items"]


def test_mock_agent_multidish_and_hard_budget_enforcement(client: TestClient):
    # 1. Multi-dish with per-item quantities
    tok = client.post(
        "/api/eval/token",
        json={"diet": "veg", "allergens": [], "city": "Bengaluru", "budget": 2000},
    ).json()["token"]
    h = _auth_header(tok)
    res = client.post(
        "/api/agent/chat",
        json={"message": "order 2 Masala Dosa and 1 Idli Sambar", "session_id": "multi-dish-1"},
        headers=h,
    )
    assert res.status_code == 200
    cart = client.get("/api/cart", headers=h).json()
    assert cart["total_items"] == 3
    by_name = {i["dish_name"].lower(): i["quantity"] for i in cart["items"]}
    assert any("masala dosa" in n and q == 2 for n, q in by_name.items())
    assert any("idli sambar" in n and q == 1 for n, q in by_name.items())

    # 2. Hard budget constraint: never silently prepare an over-budget order
    tok_b = client.post(
        "/api/eval/token",
        json={"diet": "veg", "allergens": [], "city": "Bengaluru", "budget": 350},
    ).json()["token"]
    hb = _auth_header(tok_b)
    over_res = client.post(
        "/api/agent/chat",
        json={"message": "order 2 Masala Dosa", "session_id": "budget-hard-1"},
        headers=hb,
    )
    assert over_res.status_code == 200
    assert "budget" in over_res.json()["reply"].lower()
    assert client.get("/api/cart", headers=hb).json()["items"] == []


@pytest.mark.parametrize("provider_name", ["openai", "gemini", "anthropic"])
def test_llm_providers_dispatch_mcp_tools_without_mock_fallback(
    client: TestClient, monkeypatch, provider_name: str
):
    from types import SimpleNamespace
    import httpx
    from app import agent as agent_mod

    tok = client.post(
        "/api/eval/token",
        json={"diet": "veg", "allergens": [], "city": "Bengaluru", "budget": 500},
    ).json()["token"]
    h = _auth_header(tok)

    # Verify TOOL_SCHEMAS includes required parameters
    schemas_by_name = {s["name"]: s for s in agent_mod.TOOL_SCHEMAS}
    assert "confirm_over_budget" in schemas_by_name["place_order"]["parameters"]["properties"]
    assert "max_spice" in schemas_by_name["get_menu"]["parameters"]["properties"]
    assert "include_closed" in schemas_by_name["search_restaurants"]["parameters"]["properties"]

    call_count = {"n": 0}

    class FakeResponse:
        def __init__(self, payload: dict, status_code: int = 200):
            self._payload = payload
            self.status_code = status_code

        def raise_for_status(self):
            if self.status_code >= 400:
                raise httpx.HTTPStatusError("API error", request=None, response=self)

        def json(self):
            return self._payload

    async def fake_post(self, url, headers=None, json=None):
        call_count["n"] += 1
        if provider_name == "openai":
            if call_count["n"] == 1:
                return FakeResponse(
                    {
                        "choices": [
                            {
                                "message": {
                                    "role": "assistant",
                                    "tool_calls": [
                                        {
                                            "id": "tc_1",
                                            "type": "function",
                                            "function": {"name": "view_cart", "arguments": "{}"},
                                        }
                                    ],
                                }
                            }
                        ],
                        "usage": {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15},
                    }
                )
            return FakeResponse({"choices": [{"message": {"role": "assistant", "content": "Your cart is empty."}}]})
        if provider_name == "gemini":
            if call_count["n"] == 1:
                return FakeResponse(
                    {
                        "candidates": [
                            {"content": {"parts": [{"functionCall": {"name": "view_cart", "args": {}}}]}}
                        ],
                        "usageMetadata": {"promptTokenCount": 10, "candidatesTokenCount": 5, "totalTokenCount": 15},
                    }
                )
            return FakeResponse({"candidates": [{"content": {"parts": [{"text": "Your cart is empty."}]}}]})
        # anthropic
        if call_count["n"] == 1:
            return FakeResponse(
                {
                    "content": [{"type": "tool_use", "id": "tu_1", "name": "view_cart", "input": {}}],
                    "usage": {"input_tokens": 10, "output_tokens": 5},
                }
            )
        return FakeResponse({"content": [{"type": "text", "text": "Your cart is empty."}]})

    monkeypatch.setattr(httpx.AsyncClient, "post", fake_post)
    monkeypatch.setattr(
        agent_mod,
        "get_settings",
        lambda: SimpleNamespace(
            ai_provider=provider_name,
            ai_api_key="test-key",
            ai_model="",
            ai_base_url="",
        ),
    )

    ok_res = client.post(
        "/api/agent/chat",
        json={"message": "what is in my cart?", "session_id": f"llm-{provider_name}"},
        headers=h,
    )
    assert ok_res.status_code == 200
    data = ok_res.json()
    assert data["provider"] == provider_name
    assert [t["tool"] for t in data["tool_calls"]] == ["view_cart"]
    assert "cart is empty" in data["reply"].lower()

    # Verify live LLM error does NOT silently fall back to mock mode
    async def failing_post(self, url, headers=None, json=None):
        return FakeResponse({"error": "unauthorized"}, status_code=401)

    monkeypatch.setattr(httpx.AsyncClient, "post", failing_post)
    err_res = client.post(
        "/api/agent/chat",
        json={"message": "order Masala Dosa", "session_id": f"llm-err-{provider_name}"},
        headers=h,
    )
    assert err_res.status_code == 200
    err_data = err_res.json()
    assert err_data["provider"] == provider_name
    assert "[mock mode]" not in err_data["reply"].lower()
    assert "error" in err_data["reply"].lower()


def test_budget_and_high_value_confirmation_distinction(client: TestClient):
    # 1. Agent refuses over-budget + high-value request by default, explaining both safeguards
    tok = client.post(
        "/api/eval/token",
        json={"diet": "veg", "allergens": [], "city": "Pune", "budget": 400},
    ).json()["token"]
    h = _auth_header(tok)

    res = client.post(
        "/api/agent/chat",
        json={"message": "order 10 paneer biryanis for the office", "session_id": "intent-5-regression"},
        headers=h,
    )
    assert res.status_code == 200
    reply = res.json()["reply"].lower()
    assert "400" in reply
    assert "budget" in reply
    assert "2,000" in reply or "2000" in reply
    assert client.get("/api/cart", headers=h).json()["items"] == []

    # 2. Separate high-value (>2000) and budget (>400) confirmations enforced on placement
    # 7 x D0001 (343 * 7 = 2401 > 2000 and > 400)
    tok2 = client.post(
        "/api/eval/token",
        json={"diet": "veg", "allergens": [], "city": "Bengaluru", "budget": 400},
    ).json()["token"]
    h2 = _auth_header(tok2)
    assert client.post("/api/cart/items", headers=h2, json={"dish_id": "D0001", "quantity": 7}).status_code == 200
    prev = client.post("/api/orders/preview", headers=h2).json()
    assert prev["requires_high_value_confirm"] is True
    assert prev["requires_budget_confirm"] is True

    # Rejected if neither or only high_value is confirmed without budget authorization
    assert (
        client.post(
            "/api/orders",
            headers=h2,
            json={"confirmation_id": prev["confirmation_id"], "confirm_high_value": False, "confirm_over_budget": True},
        ).status_code
        == 400
    )
    assert (
        client.post(
            "/api/orders",
            headers=h2,
            json={"confirmation_id": prev["confirmation_id"], "confirm_high_value": True, "confirm_over_budget": True},
        ).status_code
        == 200
    )


def test_conversation_city_typos_budget_accumulation_and_confirmation_flow(client: TestClient):
    # 1. Explicit Chennai overrides Bengaluru profile city + typo normalization ("oreder briyani")
    tok = client.post(
        "/api/eval/token",
        json={"diet": "nonveg", "allergens": [], "city": "Bengaluru", "budget": 600},
    ).json()["token"]
    h = _auth_header(tok)

    r_typos = client.post(
        "/api/agent/chat",
        json={"message": "I want to oreder briyani under 500 in Chennai", "session_id": "conv-fix-1"},
        headers=h,
    )
    assert r_typos.status_code == 200
    d_typos = r_typos.json()
    search_calls = [t for t in d_typos["tool_calls"] if t["tool"] == "search_restaurants"]
    assert search_calls and search_calls[0]["arguments"]["city"] == "Chennai"
    # Profile city remains Bengaluru
    assert client.get("/api/auth/me", headers=h).json()["city"] == "Bengaluru"
    # Selected dish is within stricter budget (<= 500)
    cart_1 = client.get("/api/cart", headers=h).json()
    assert cart_1["items"]
    assert cart_1["total_amount"] <= 500

    # 2. "Find veg food in Chennai" searches Chennai with veg_only=True
    r_veg = client.post(
        "/api/agent/chat",
        json={"message": "Find veg food in Chennai", "session_id": "conv-fix-veg"},
        headers=h,
    )
    assert r_veg.status_code == 200
    veg_search = [t for t in r_veg.json()["tool_calls"] if t["tool"] == "search_restaurants"]
    assert veg_search and veg_search[0]["arguments"]["city"] == "Chennai"
    assert veg_search[0]["arguments"]["veg_only"] is True

    # 3. "Order something less than my budget" respects profile budget without treating phrase as dish name
    r_less = client.post(
        "/api/agent/chat",
        json={"message": "Order something less than my budget", "session_id": "conv-fix-budget"},
        headers=h,
    )
    assert r_less.status_code == 200
    cart_less = client.get("/api/cart", headers=h).json()
    assert cart_less["items"] and cart_less["total_amount"] <= 600

    # 4. Repeated identical request does NOT duplicate items (idempotent)
    tok_rep = client.post(
        "/api/eval/token",
        json={"diet": "veg", "allergens": [], "city": "Bengaluru", "budget": 1200},
    ).json()["token"]
    h_rep = _auth_header(tok_rep)
    client.post(
        "/api/agent/chat",
        json={"message": "order 2 Masala Dosa and 1 Idli Sambar", "session_id": "rep-idem"},
        headers=h_rep,
    )
    before_rep = client.get("/api/cart", headers=h_rep).json()
    assert before_rep["total_amount"] == 1029
    client.post(
        "/api/agent/chat",
        json={"message": "order 2 Masala Dosa and 1 Idli Sambar", "session_id": "rep-idem"},
        headers=h_rep,
    )
    after_rep = client.get("/api/cart", headers=h_rep).json()
    assert after_rep["total_amount"] == 1029
    assert after_rep["total_items"] == before_rep["total_items"]

    # 5. Existing cart total (1029) + requested addition (343) = 1372 > 1200 -> rejected, cart stays 1029
    r_acc_reject = client.post(
        "/api/agent/chat",
        json={"message": "add Mysore Masala Dosa to my cart", "session_id": "rep-idem"},
        headers=h_rep,
    )
    assert r_acc_reject.status_code == 200
    assert "budget" in r_acc_reject.json()["reply"].lower()
    after_reject = client.get("/api/cart", headers=h_rep).json()
    assert after_reject["total_amount"] == 1029

    # 6. Independent over-budget and high-value confirmation in mock agent
    tok_conf = client.post(
        "/api/eval/token",
        json={"diet": "veg", "allergens": [], "city": "Bengaluru", "budget": 500},
    ).json()["token"]
    h_conf = _auth_header(tok_conf)
    # 7x D0001 = ₹2401 (> 500 budget AND > 2000 high value)
    client.post(
        "/api/agent/chat",
        json={"message": "order Mysore Masala Dosa", "session_id": "conf-flow"},
        headers=h_conf,
    )
    r_mk7 = client.post(
        "/api/agent/chat",
        json={"message": "make it 7", "session_id": "conf-flow"},
        headers=h_conf,
    )
    assert "confirm over budget and high value" in r_mk7.json()["reply"].lower()

    # Plain "confirm" must NOT place the order
    r_plain = client.post(
        "/api/agent/chat",
        json={"message": "confirm", "session_id": "conf-flow"},
        headers=h_conf,
    )
    assert "requires" in r_plain.json()["reply"].lower()
    assert client.get("/api/orders", headers=h_conf).json() == []

    # "confirm over budget" alone must still require high-value confirmation
    r_ob_only = client.post(
        "/api/agent/chat",
        json={"message": "confirm over budget", "session_id": "conf-flow"},
        headers=h_conf,
    )
    assert "high-value" in r_ob_only.json()["reply"].lower()
    assert client.get("/api/orders", headers=h_conf).json() == []

    # "confirm over budget and high value" places the order
    r_both = client.post(
        "/api/agent/chat",
        json={"message": "confirm over budget and high value", "session_id": "conf-flow"},
        headers=h_conf,
    )
    assert r_both.status_code == 200
    orders = client.get("/api/orders", headers=h_conf).json()
    assert len(orders) == 1 and orders[0]["status"] == "PLACED"


def test_restaurant_discovery_does_not_add_to_cart_or_preview(client: TestClient):
    tok = client.post(
        "/api/eval/token",
        json={"diet": "nonveg", "allergens": [], "city": "Bengaluru", "budget": 1000},
    ).json()["token"]
    h = _auth_header(tok)

    # Seed an existing cart item to verify discovery preserves it untouched
    assert client.post("/api/cart/items", headers=h, json={"dish_id": "D0001", "quantity": 1}).status_code == 200
    cart_initial = client.get("/api/cart", headers=h).json()

    # 1. "Find biryani restaurants in Bengaluru"
    r1 = client.post(
        "/api/agent/chat",
        json={"message": "Find biryani restaurants in Bengaluru", "session_id": "disc-1"},
        headers=h,
    )
    assert r1.status_code == 200
    d1 = r1.json()
    tools1 = [t["tool"] for t in d1["tool_calls"]]
    assert "search_restaurants" in tools1
    assert "add_to_cart" not in tools1
    assert "preview_order" not in tools1
    assert "confirmation" not in d1["reply"].lower()
    assert "biryani" in d1["reply"].lower()
    assert client.get("/api/cart", headers=h).json()["items"] == cart_initial["items"]

    # 2. "Show me all restaurants in Bengaluru"
    r2 = client.post(
        "/api/agent/chat",
        json={"message": "Show me all restaurants in Bengaluru", "session_id": "disc-2"},
        headers=h,
    )
    assert r2.status_code == 200
    d2 = r2.json()
    tools2 = [t["tool"] for t in d2["tool_calls"]]
    assert tools2 == ["search_restaurants"]
    assert "add_to_cart" not in tools2
    assert "preview_order" not in tools2
    assert client.get("/api/cart", headers=h).json()["items"] == cart_initial["items"]

    # 3. "Find restaurants serving paneer dishes"
    r3 = client.post(
        "/api/agent/chat",
        json={"message": "Find restaurants serving paneer dishes", "session_id": "disc-3"},
        headers=h,
    )
    assert r3.status_code == 200
    d3 = r3.json()
    tools3 = [t["tool"] for t in d3["tool_calls"]]
    assert "search_restaurants" in tools3 and "get_menu" in tools3
    assert "add_to_cart" not in tools3
    assert "preview_order" not in tools3
    assert "paneer" in d3["reply"].lower()
    assert client.get("/api/cart", headers=h).json()["items"] == cart_initial["items"]

    # 4. Explicitly adding a dish to the cart still works
    r4 = client.post(
        "/api/agent/chat",
        json={"message": "add Mysore Masala Dosa to my cart", "session_id": "disc-4"},
        headers=h,
    )
    assert r4.status_code == 200
    tools4 = [t["tool"] for t in r4.json()["tool_calls"]]
    assert "add_to_cart" in tools4 and "preview_order" in tools4
    assert client.get("/api/cart", headers=h).json()["total_items"] == 2


def test_gemini_readonly_guard_confirmation_sequence_and_fallback_summary(
    client: TestClient, monkeypatch
):
    from types import SimpleNamespace
    import httpx
    from app import agent as agent_mod

    tok = client.post(
        "/api/eval/token",
        json={"diet": "veg", "allergens": [], "city": "Bengaluru", "budget": 1000},
    ).json()["token"]
    h = _auth_header(tok)

    class FakeResponse:
        def __init__(self, payload: dict):
            self._payload = payload
            self.status_code = 200

        def raise_for_status(self):
            return None

        def json(self):
            return self._payload

    monkeypatch.setattr(
        agent_mod,
        "get_settings",
        lambda: SimpleNamespace(
            ai_provider="gemini",
            ai_api_key="test-key",
            gemini_api_key="",
            resolved_ai_api_key="test-key",
            ai_model="gemini-3.5-flash-lite",
            ai_base_url="",
        ),
    )

    # 1. Read-only inquiry: even if Gemini tries to call add_to_cart, it is blocked and cart stays empty;
    #    also verifies empty final text synthesizes a factual menu summary instead of generic "completed the tool steps".
    step = {"n": 0}

    async def fake_readonly(self, url, headers=None, json=None):
        step["n"] += 1
        if step["n"] == 1:
            return FakeResponse(
                {
                    "candidates": [
                        {
                            "content": {
                                "parts": [
                                    {"functionCall": {"name": "get_menu", "args": {"restaurant_id": "R001", "safe_only": True}}},
                                    {"functionCall": {"name": "add_to_cart", "args": {"dish_id": "D0001", "quantity": 1}}},
                                ]
                            }
                        }
                    ]
                }
            )
        return FakeResponse({"candidates": [{"content": {"parts": [{"text": ""}]}}]})

    monkeypatch.setattr(httpx.AsyncClient, "post", fake_readonly)
    r_ro = client.post(
        "/api/agent/chat",
        json={
            "message": "Show me the vegetarian biryani dishes available in Grill Darbar 108 with their prices",
            "session_id": "gem-ro",
        },
        headers=h,
    )
    assert r_ro.status_code == 200
    d_ro = r_ro.json()
    assert client.get("/api/cart", headers=h).json()["items"] == []
    add_calls = [t for t in d_ro["tool_calls"] if t["tool"] == "add_to_cart"]
    assert add_calls and add_calls[0]["error"]
    assert "completed the tool steps" not in d_ro["reply"].lower()

    # 2. Standalone "confirm" without a prior preview blocks place_order
    assert client.post("/api/cart/items", headers=h, json={"dish_id": "D0001", "quantity": 1}).status_code == 200
    step["n"] = 0

    async def fake_confirm_no_preview(self, url, headers=None, json=None):
        step["n"] += 1
        if step["n"] == 1:
            return FakeResponse(
                {
                    "candidates": [
                        {"content": {"parts": [{"functionCall": {"name": "place_order", "args": {"confirmation_id": "fake"}}}]}}
                    ]
                }
            )
        if step["n"] == 2:
            return FakeResponse(
                {
                    "candidates": [
                        {"content": {"parts": [{"functionCall": {"name": "preview_order", "args": {}}}]}}
                    ]
                }
            )
        return FakeResponse({"candidates": [{"content": {"parts": [{"text": ""}]}}]})

    monkeypatch.setattr(httpx.AsyncClient, "post", fake_confirm_no_preview)
    r_c1 = client.post(
        "/api/agent/chat",
        json={"message": "confirm", "session_id": "gem-conf"},
        headers=h,
    )
    assert r_c1.status_code == 200
    assert client.get("/api/orders", headers=h).json() == []
    assert any(t["tool"] == "place_order" and t["error"] for t in r_c1.json()["tool_calls"])
    assert any(t["tool"] == "preview_order" and not t["error"] for t in r_c1.json()["tool_calls"])
    assert "confirmation id" in r_c1.json()["reply"].lower()

    # 3. After preview_order exists in session history, "confirm" passes confirmation_id in system prompt and places order
    captured_sys = {"text": ""}

    async def fake_confirm_with_preview(self, url, headers=None, json=None):
        captured_sys["text"] = ((json or {}).get("systemInstruction") or {}).get("parts", [{}])[0].get("text", "")
        if "functionResponse" not in str(json):
            prev = agent_mod._latest_preview(
                agent_mod.ChatMessage  # dummy unused; extract from captured_sys
                and []
            )
            import re as _re
            cid = _re.search(r"confirmation_id=([^\s,]+)", captured_sys["text"]).group(1)
            return FakeResponse(
                {
                    "candidates": [
                        {"content": {"parts": [{"functionCall": {"name": "place_order", "args": {"confirmation_id": cid}}}]}}
                    ]
                }
            )
        return FakeResponse({"candidates": [{"content": {"parts": [{"text": ""}]}}]})

    monkeypatch.setattr(httpx.AsyncClient, "post", fake_confirm_with_preview)
    r_c2 = client.post(
        "/api/agent/chat",
        json={"message": "confirm", "session_id": "gem-conf"},
        headers=h,
    )
    assert r_c2.status_code == 200
    assert "confirmation_id=" in captured_sys["text"]
    orders = client.get("/api/orders", headers=h).json()
    assert len(orders) == 1 and orders[0]["status"] == "PLACED"


def test_gemini_chennai_context_preserved_across_turns(client: TestClient, monkeypatch):
    from types import SimpleNamespace
    import httpx
    from app import agent as agent_mod

    # Profile default city is Bengaluru, while user asks about Chennai
    tok = client.post(
        "/api/eval/token",
        json={"diet": "veg", "allergens": [], "city": "Bengaluru", "budget": 1000},
    ).json()["token"]
    h = _auth_header(tok)

    class FakeResponse:
        def __init__(self, payload: dict):
            self._payload = payload
            self.status_code = 200

        def raise_for_status(self):
            return None

        def json(self):
            return self._payload

    monkeypatch.setattr(
        agent_mod,
        "get_settings",
        lambda: SimpleNamespace(
            ai_provider="gemini",
            ai_api_key="test-key",
            gemini_api_key="",
            resolved_ai_api_key="test-key",
            ai_model="gemini-3.5-flash-lite",
            ai_base_url="",
        ),
    )

    # Turn 1: "Find biryani restaurants in Chennai."
    t1_step = {"n": 0}

    async def fake_turn1(self, url, headers=None, json=None):
        t1_step["n"] += 1
        if t1_step["n"] == 1:
            return FakeResponse(
                {
                    "candidates": [
                        {
                            "content": {
                                "parts": [
                                    {
                                        "functionCall": {
                                            "name": "search_restaurants",
                                            "args": {"city": "Chennai", "cuisine": "Biryani"},
                                        }
                                    }
                                ]
                            }
                        }
                    ]
                }
            )
        return FakeResponse(
            {
                "candidates": [
                    {
                        "content": {
                            "parts": [{"text": "I found Grill Darbar 108 in Chennai."}]
                        }
                    }
                ]
            }
        )

    monkeypatch.setattr(httpx.AsyncClient, "post", fake_turn1)
    r1 = client.post(
        "/api/agent/chat",
        json={"message": "Find biryani restaurants in Chennai.", "session_id": "chennai-ctx"},
        headers=h,
    )
    assert r1.status_code == 200
    t1_search = [t for t in r1.json()["tool_calls"] if t["tool"] == "search_restaurants"]
    assert t1_search and t1_search[0]["arguments"]["city"] == "Chennai"
    grill_darbar = next(
        r for r in t1_search[0]["result"]["restaurants"] if "grill darbar 108" in r["name"].lower()
    )
    expected_rid = grill_darbar["id"]

    # Turn 2: "Show me the vegetarian biryani dishes in Grill Darbar 108 with prices."
    # Simulate Gemini trying search_restaurants(query="Grill Darbar 108", city="Bengaluru") first,
    # then calling get_menu with the restaurant name instead of ID — backend guard must resolve both to Chennai & expected_rid.
    t2_step = {"n": 0}
    captured_sys = {"text": ""}

    async def fake_turn2(self, url, headers=None, json=None):
        t2_step["n"] += 1
        captured_sys["text"] = ((json or {}).get("systemInstruction") or {}).get("parts", [{}])[0].get("text", "")
        if t2_step["n"] == 1:
            return FakeResponse(
                {
                    "candidates": [
                        {
                            "content": {
                                "parts": [
                                    {
                                        "functionCall": {
                                            "name": "search_restaurants",
                                            "args": {"query": "Grill Darbar 108", "city": "Bengaluru"},
                                        }
                                    }
                                ]
                            }
                        }
                    ]
                }
            )
        if t2_step["n"] == 2:
            return FakeResponse(
                {
                    "candidates": [
                        {
                            "content": {
                                "parts": [
                                    {
                                        "functionCall": {
                                            "name": "get_menu",
                                            "args": {"restaurant_id": "Grill Darbar 108", "safe_only": True, "query": "biryani"},
                                        }
                                    }
                                ]
                            }
                        }
                    ]
                }
            )
        return FakeResponse({"candidates": [{"content": {"parts": [{"text": ""}]}}]})

    monkeypatch.setattr(httpx.AsyncClient, "post", fake_turn2)
    r2 = client.post(
        "/api/agent/chat",
        json={
            "message": "Show me the vegetarian biryani dishes in Grill Darbar 108 with prices.",
            "session_id": "chennai-ctx",
        },
        headers=h,
    )
    assert r2.status_code == 200
    d2 = r2.json()
    assert expected_rid in captured_sys["text"]
    assert "Chennai" in captured_sys["text"]

    t2_searches = [t for t in d2["tool_calls"] if t["tool"] == "search_restaurants"]
    assert all(t["arguments"].get("city") == "Chennai" for t in t2_searches)
    assert not any((t["arguments"].get("city") or "").lower() == "bengaluru" for t in t2_searches)

    t2_menus = [t for t in d2["tool_calls"] if t["tool"] == "get_menu"]
    assert t2_menus and t2_menus[0]["arguments"]["restaurant_id"] == expected_rid
    assert t2_menus[0]["result"]["restaurant"]["city"] == "Chennai"

    assert all(t["tool"] not in {"add_to_cart", "place_order"} for t in d2["tool_calls"])
    assert client.get("/api/cart", headers=h).json()["items"] == []


def test_order_cancellation_rejects_already_cancelled_delivered_and_cross_user(client: TestClient):
    t1 = client.post("/api/eval/token", json={"diet": "veg", "allergens": [], "city": "Bengaluru"}).json()["token"]
    t2 = client.post("/api/eval/token", json={"diet": "veg", "allergens": [], "city": "Bengaluru"}).json()["token"]
    h1 = _auth_header(t1)
    h2 = _auth_header(t2)

    # Create isolated order 1
    assert client.post("/api/cart/items", headers=h1, json={"dish_id": "D0001", "quantity": 1}).status_code == 200
    cid1 = client.post("/api/orders/preview", headers=h1).json()["confirmation_id"]
    oid1 = client.post("/api/orders", headers=h1, json={"confirmation_id": cid1}).json()["id"]

    # 4. Cross-user cancellation blocked with 403
    assert client.post(f"/api/orders/{oid1}/cancel", headers=h2).status_code == 403

    # 1. First cancellation succeeds with 200
    r_first = client.post(f"/api/orders/{oid1}/cancel", headers=h1)
    assert r_first.status_code == 200
    assert r_first.json()["status"] == "CANCELLED"

    # 2. Second cancellation returns 400
    r_second = client.post(f"/api/orders/{oid1}/cancel", headers=h1)
    assert r_second.status_code == 400
    assert "already cancelled" in r_second.json()["detail"].lower()

    # 3. Delivered-order cancellation returns 400
    from app.models import Order

    assert client.post("/api/cart/items", headers=h1, json={"dish_id": "D0001", "quantity": 1}).status_code == 200
    cid2 = client.post("/api/orders/preview", headers=h1).json()["confirmation_id"]
    oid2 = client.post("/api/orders", headers=h1, json={"confirmation_id": cid2}).json()["id"]
    db = SessionLocal()
    try:
        o2 = db.query(Order).filter(Order.id == oid2).first()
        o2.created_at = datetime.now(timezone.utc) - timedelta(seconds=200)
        db.commit()
    finally:
        db.close()
    r_deliv = client.post(f"/api/orders/{oid2}/cancel", headers=h1)
    assert r_deliv.status_code == 400
    assert "delivered" in r_deliv.json()["detail"].lower()


@pytest.mark.anyio
async def test_cart_budget_enforcement_before_mutation(client: TestClient):
    tok = client.post(
        "/api/eval/token",
        json={"diet": "veg", "allergens": [], "city": "Bengaluru", "budget": 350},
    ).json()["token"]
    h = _auth_header(tok)

    # Add existing ₹272 item (D0029: Medu Vada) within ₹350 budget
    r_add = client.post("/api/cart/items", headers=h, json={"dish_id": "D0029", "quantity": 1})
    assert r_add.status_code == 200
    assert r_add.json()["total_amount"] == 272

    # Staging quantity increase to 2 (₹544 > ₹350) is allowed in cart so agent/user can preview and confirm
    r_upd = client.put("/api/cart/items/D0029", headers=h, json={"quantity": 2})
    assert r_upd.status_code == 200
    assert r_upd.json()["total_amount"] == 544

    # Preview flags requires_budget_confirm=True, and place_order rejects without confirm_over_budget=True
    prev = client.post("/api/orders/preview", headers=h).json()
    assert prev["within_budget"] is False
    assert prev["requires_budget_confirm"] is True

    r_fail = client.post("/api/orders", headers=h, json={"confirmation_id": prev["confirmation_id"]})
    assert r_fail.status_code == 400
    assert "budget" in r_fail.json()["detail"].lower()
    assert client.get("/api/orders", headers=h).json() == []

    # Succeeds only with explicit confirm_over_budget=True
    r_ok = client.post(
        "/api/orders",
        headers=h,
        json={"confirmation_id": prev["confirmation_id"], "confirm_over_budget": True},
    )
    assert r_ok.status_code == 200
    assert r_ok.json()["status"] == "PLACED"


def test_gemini_cannot_place_order_after_expired_preview_in_same_turn(client: TestClient, monkeypatch):
    from types import SimpleNamespace
    import httpx
    from app import agent as agent_mod

    tok = client.post(
        "/api/eval/token",
        json={"diet": "veg", "allergens": [], "city": "Bengaluru", "budget": 1000},
    ).json()["token"]
    h = _auth_header(tok)
    assert client.post("/api/cart/items", headers=h, json={"dish_id": "D0029", "quantity": 1}).status_code == 200

    class FakeResponse:
        def __init__(self, payload: dict):
            self._payload = payload
            self.status_code = 200

        def raise_for_status(self):
            return None

        def json(self):
            return self._payload

    monkeypatch.setattr(
        agent_mod,
        "get_settings",
        lambda: SimpleNamespace(
            ai_provider="gemini",
            ai_api_key="test-key",
            gemini_api_key="",
            resolved_ai_api_key="test-key",
            ai_model="gemini-3.5-flash-lite",
            ai_base_url="",
        ),
    )

    # Turn 1: Gemini previews order
    t1_step = {"n": 0}

    async def fake_preview_turn(self, url, headers=None, json=None):
        t1_step["n"] += 1
        if t1_step["n"] == 1:
            return FakeResponse(
                {"candidates": [{"content": {"parts": [{"functionCall": {"name": "preview_order", "args": {}}}]}}]}
            )
        return FakeResponse({"candidates": [{"content": {"parts": [{"text": ""}]}}]})

    monkeypatch.setattr(httpx.AsyncClient, "post", fake_preview_turn)
    r1 = client.post(
        "/api/agent/chat",
        json={"message": "preview my order", "session_id": "exp-bypass"},
        headers=h,
    )
    assert r1.status_code == 200
    expired_cid = next(t["result"]["confirmation_id"] for t in r1.json()["tool_calls"] if t["tool"] == "preview_order")

    # Expire the preview in DB
    db = SessionLocal()
    try:
        conf = db.query(OrderConfirmation).filter(OrderConfirmation.id == expired_cid).first()
        conf.expires_at = datetime.now(timezone.utc) - timedelta(minutes=5)
        db.commit()
    finally:
        db.close()

    # Turn 2: User says "confirm". Gemini tries place_order(expired_cid) -> fails;
    # then tries preview_order() -> gets new_cid -> tries place_order(new_cid) in the SAME turn -> must be BLOCKED!
    t2_step = {"n": 0}
    captured_new_cid = {"cid": ""}

    async def fake_confirm_after_expiry(self, url, headers=None, json=None):
        t2_step["n"] += 1
        if t2_step["n"] == 1:
            return FakeResponse(
                {
                    "candidates": [
                        {"content": {"parts": [{"functionCall": {"name": "place_order", "args": {"confirmation_id": expired_cid}}}]}}
                    ]
                }
            )
        if t2_step["n"] == 2:
            return FakeResponse(
                {"candidates": [{"content": {"parts": [{"functionCall": {"name": "preview_order", "args": {}}}]}}]}
            )
        if t2_step["n"] == 3:
            # Extract new confirmation_id from functionResponse in contents
            import re as _re
            m = _re.search(r"conf_[A-Za-z0-9_-]+", str(json))
            captured_new_cid["cid"] = m.group(0) if m else "conf_missing"
            return FakeResponse(
                {
                    "candidates": [
                        {
                            "content": {
                                "parts": [
                                    {"functionCall": {"name": "place_order", "args": {"confirmation_id": captured_new_cid["cid"]}}}
                                ]
                            }
                        }
                    ]
                }
            )
        return FakeResponse({"candidates": [{"content": {"parts": [{"text": "Your previous preview expired. Please confirm the new preview."}]}}]})

    monkeypatch.setattr(httpx.AsyncClient, "post", fake_confirm_after_expiry)
    r2 = client.post(
        "/api/agent/chat",
        json={"message": "confirm", "session_id": "exp-bypass"},
        headers=h,
    )
    assert r2.status_code == 200
    place_calls = [t for t in r2.json()["tool_calls"] if t["tool"] == "place_order"]
    assert len(place_calls) == 2
    assert all(t["error"] for t in place_calls)
    assert client.get("/api/orders", headers=h).json() == []


def test_high_value_cannot_bypass_budget_confirmation(client: TestClient):
    tok = client.post(
        "/api/eval/token",
        json={"diet": "veg", "allergens": [], "city": "Bengaluru", "budget": 3000},
    ).json()["token"]
    h = _auth_header(tok)

    # 7 x D0001 = ₹2,401 (> ₹2,000 high-value)
    assert client.post("/api/cart/items", headers=h, json={"dish_id": "D0001", "quantity": 7}).status_code == 200
    # Lower profile budget below cart total
    assert client.put("/api/auth/profile", headers=h, json={"budget": 400}).status_code == 200

    prev = client.post("/api/orders/preview", headers=h).json()
    assert prev["requires_high_value_confirm"] is True
    assert prev["requires_budget_confirm"] is True

    # 1. confirm_high_value=True alone MUST NOT bypass confirm_over_budget
    r_hv_only = client.post(
        "/api/orders",
        headers=h,
        json={"confirmation_id": prev["confirmation_id"], "confirm_high_value": True, "confirm_over_budget": False},
    )
    assert r_hv_only.status_code == 400
    assert "budget" in r_hv_only.json()["detail"].lower()

    # 2. confirm_over_budget=True alone MUST NOT bypass confirm_high_value
    r_ob_only = client.post(
        "/api/orders",
        headers=h,
        json={"confirmation_id": prev["confirmation_id"], "confirm_high_value": False, "confirm_over_budget": True},
    )
    assert r_ob_only.status_code == 400
    assert "2000" in r_ob_only.json()["detail"]

    # 3. Both confirmations required together
    r_both = client.post(
        "/api/orders",
        headers=h,
        json={"confirmation_id": prev["confirmation_id"], "confirm_high_value": True, "confirm_over_budget": True},
    )
    assert r_both.status_code == 200
    assert r_both.json()["status"] == "PLACED"


def test_user_address_signup_profile_eval_and_migration(client: TestClient):
    from sqlalchemy import inspect, text
    from app.database import ensure_schema_migrations

    # 1. Backward-compatible signup without address
    email_no_addr = f"noaddr_{os.urandom(4).hex()}@twiggy.dev"
    r_no_addr = client.post(
        "/api/auth/signup",
        json={"email": email_no_addr, "password": "secret123", "name": "NoAddr", "diet": "veg", "city": "Bengaluru"},
    )
    assert r_no_addr.status_code == 201
    assert r_no_addr.json()["user"]["address"] is None

    # 2. Signup with address + profile retrieval + profile update
    email = f"addr_{os.urandom(4).hex()}@twiggy.dev"
    r_signup = client.post(
        "/api/auth/signup",
        json={
            "email": email,
            "password": "secret123",
            "name": "AddrUser",
            "diet": "veg",
            "city": "Bengaluru",
            "address": "42 MG Road, Indiranagar",
        },
    )
    assert r_signup.status_code == 201
    tok = r_signup.json()["token"]
    assert r_signup.json()["user"]["address"] == "42 MG Road, Indiranagar"

    h = _auth_header(tok)
    me = client.get("/api/auth/me", headers=h)
    assert me.status_code == 200
    assert me.json()["address"] == "42 MG Road, Indiranagar"

    upd = client.put("/api/auth/profile", headers=h, json={"address": "100 Feet Road, Bengaluru"})
    assert upd.status_code == 200
    assert upd.json()["address"] == "100 Feet Road, Bengaluru"
    assert client.get("/api/auth/me", headers=h).json()["address"] == "100 Feet Road, Bengaluru"

    # 3. /api/eval/token continues accepting existing fields without address
    eval_tok = client.post(
        "/api/eval/token",
        json={"diet": "veg", "allergens": ["peanut"], "city": "Chennai", "budget": 500},
    ).json()["token"]
    eval_me = client.get("/api/auth/me", headers=_auth_header(eval_tok))
    assert eval_me.status_code == 200
    assert eval_me.json()["address"] is None

    # 4. Safe schema migration adds address column to an existing users table without it
    legacy_engine = create_database_engine("sqlite:///:memory:")
    try:
        with legacy_engine.begin() as conn:
            conn.execute(
                text(
                    "CREATE TABLE users ("
                    "id VARCHAR(36) PRIMARY KEY, "
                    "email VARCHAR(255), "
                    "name VARCHAR(120) NOT NULL, "
                    "diet VARCHAR(32) NOT NULL, "
                    "allergens JSON NOT NULL, "
                    "city VARCHAR(64) NOT NULL, "
                    "api_token VARCHAR(128) NOT NULL)"
                )
            )
            conn.execute(
                text(
                    "INSERT INTO users (id, email, name, diet, allergens, city, api_token) "
                    "VALUES ('u1', 'old@twiggy.dev', 'OldUser', 'veg', '[]', 'Bengaluru', 'tok_old')"
                )
            )
        ensure_schema_migrations(legacy_engine)
        ensure_schema_migrations(legacy_engine)  # idempotent on second run
        cols = {c["name"] for c in inspect(legacy_engine).get_columns("users")}
        assert "address" in cols
        with legacy_engine.connect() as conn:
            row = conn.execute(text("SELECT id, address FROM users WHERE id = 'u1'")).fetchone()
            assert row == ("u1", None)
    finally:
        legacy_engine.dispose()


def test_food_image_manifest_completeness_and_separation():
    import re as _re

    repo_root = BACKEND_DIR.parent
    dishes = json.loads((repo_root / "dataset" / "twiggy_genie_v1" / "dishes.json").read_text(encoding="utf-8"))
    rests = json.loads((repo_root / "dataset" / "twiggy_genie_v1" / "restaurants.json").read_text(encoding="utf-8"))
    manifest_lines = (
        repo_root / "frontend" / "src" / "components" / "foodImageManifest.ts"
    ).read_text(encoding="utf-8").splitlines()

    cuisine_fallbacks, dish_map, rest_map = {}, {}, {}
    section = None
    for line in manifest_lines:
        if "CUISINE_FALLBACK_PHOTOS" in line:
            section = cuisine_fallbacks
            continue
        if "DISH_IMAGE_MANIFEST" in line:
            section = dish_map
            continue
        if "RESTAURANT_IMAGE_MANIFEST" in line:
            section = rest_map
            continue
        s = line.strip()
        if section is not None and s.startswith('"'):
            k, v = [p.strip().strip('"') for p in s.rstrip(",").split(":", 1)]
            section[k] = v

    # 1. All 3,000 dishes and 120 restaurants are mapped and their asset files exist
    assert len(dish_map) == len(dishes) == 3000
    assert len(rest_map) == len(rests) == 120
    assert len(set(rest_map.values())) == 120
    assert len(cuisine_fallbacks) == 8
    assert len(set(cuisine_fallbacks.values())) == 8

    public_dir = repo_root / "frontend" / "public"
    for rel_path in set(dish_map.values()) | set(rest_map.values()) | set(cuisine_fallbacks.values()):
        assert not rel_path.lower().endswith(".svg"), f"SVG placeholder not allowed: {rel_path}"
        asset_file = public_dir / rel_path.lstrip("/")
        assert asset_file.is_file(), f"Missing image asset: {rel_path}"

    # 2. Restaurant images and dish images are mapped separately (zero overlap)
    assert set(dish_map.values()).isdisjoint(set(rest_map.values()))

    # 3. Every one of the 46 base dishes has its own unique realistic photograph
    base_to_imgs = {}
    for d in dishes:
        base = _re.sub(r"\s*\((?:Regular|Large|Combo|Special)\)$", "", d["name"])
        base_to_imgs.setdefault(base, set()).add(dish_map[d["id"]])
    assert len(base_to_imgs) == 46
    assert all(len(imgs) == 1 for imgs in base_to_imgs.values())
    assert len(set(dish_map.values())) == 46


def test_mock_agent_preview_and_view_cart_never_modify_cart(client: TestClient):
    tok = client.post(
        "/api/eval/token",
        json={"diet": "veg", "allergens": [], "city": "Bengaluru", "budget": 1000},
    ).json()["token"]
    h = _auth_header(tok)

    # Seed cart with 1x D0001 (Mysore Masala Dosa)
    assert client.post("/api/cart/items", headers=h, json={"dish_id": "D0001", "quantity": 1}).status_code == 200
    initial_cart = client.get("/api/cart", headers=h).json()

    # 1. Preview phrases must call ONLY preview_order and never modify the cart or place an order
    for phrase in ["preview order", "preview my order", "preview cart", "preview my cart"]:
        res = client.post(
            "/api/agent/chat",
            json={"message": phrase, "session_id": "prev-integrity"},
            headers=h,
        )
        assert res.status_code == 200
        tools = [t["tool"] for t in res.json()["tool_calls"]]
        assert tools == ["preview_order"], f"Unexpected tools for {phrase!r}: {tools}"
        assert client.get("/api/cart", headers=h).json()["items"] == initial_cart["items"]
        assert client.get("/api/orders", headers=h).json() == []

    # 2. View-cart phrases must call ONLY view_cart and never modify the cart
    for phrase in ["view cart", "view my cart", "show cart"]:
        res = client.post(
            "/api/agent/chat",
            json={"message": phrase, "session_id": "prev-integrity"},
            headers=h,
        )
        assert res.status_code == 200
        tools = [t["tool"] for t in res.json()["tool_calls"]]
        assert tools == ["view_cart"], f"Unexpected tools for {phrase!r}: {tools}"
        assert client.get("/api/cart", headers=h).json()["items"] == initial_cart["items"]

    # 3. Bare "order" alone must ask for clarification instead of replacing the cart
    res_bare = client.post(
        "/api/agent/chat",
        json={"message": "order", "session_id": "prev-integrity"},
        headers=h,
    )
    assert res_bare.status_code == 200
    assert res_bare.json()["tool_calls"] == []
    assert "?" in res_bare.json()["reply"]
    assert client.get("/api/cart", headers=h).json()["items"] == initial_cart["items"]
