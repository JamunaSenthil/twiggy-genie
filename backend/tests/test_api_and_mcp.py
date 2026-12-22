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
