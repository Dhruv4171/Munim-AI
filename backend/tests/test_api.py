from __future__ import annotations

import pytest
from httpx import ASGITransport, AsyncClient

from app.db import close_pool, open_pool
from app.main import app


@pytest.fixture(autouse=True)
async def init_db():
    await open_pool()
    yield
    await close_pool()


@pytest.mark.asyncio
async def test_health():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.get("/health")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "ok"


@pytest.mark.asyncio
async def test_dev_login_and_chat_flow():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        # 1. Dev login
        login_resp = await client.post(
            "/api/v1/auth/dev-login",
            json={"email": "alice@example.com", "name": "Alice"},
        )
        assert login_resp.status_code == 200
        profile = login_resp.json()
        assert profile["email"] == "alice@example.com"
        assert "munim_session" in login_resp.cookies

        # 2. Chat message with rule parser: "spent 450 on groceries at dmart"
        chat_resp = await client.post(
            "/api/v1/chat/messages",
            json={"content": "spent 450 on groceries at dmart"},
        )
        assert chat_resp.status_code == 200
        body = chat_resp.text
        assert "event: card" in body
        assert "confirmation" in body
        assert "Groceries" in body

        # Extract pending_action_id from the stream text
        import json
        pending_id = None
        for line in body.splitlines():
            if line.startswith("data: ") and "pending_action_id" in line:
                card_data = json.loads(line[6:])
                if card_data.get("type") == "confirmation":
                    pending_id = card_data["data"]["pending_action_id"]
                    break

        assert pending_id is not None

        # 3. Confirm proposal
        confirm_resp = await client.post(
            f"/api/v1/pending-actions/{pending_id}/confirm",
            json={},
        )
        assert confirm_resp.status_code == 200
        confirm_body = confirm_resp.text
        assert "event: done" in confirm_body or "event: card" in confirm_body

        # 4. Read dashboard
        dash_resp = await client.get("/api/v1/insights/dashboard")
        assert dash_resp.status_code == 200
        dash_data = dash_resp.json()
        assert "kpis" in dash_data
        assert dash_data["kpis"]["expense_minor"] >= 45000

