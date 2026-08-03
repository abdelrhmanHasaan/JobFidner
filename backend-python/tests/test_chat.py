"""Chat router tests — session creation, message sending, CV data extraction."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest

# ── Helpers ───────────────────────────────────────────────────────────────


async def _start_session(client, auth_headers) -> dict:
    """Start a chat session and return the response dict."""
    resp = await client.post("/api/chat/start", json={}, headers=auth_headers)
    assert resp.status_code == 200
    return resp.json()


# ── Start Chat ────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_start_chat_success(client, auth_headers):
    """Starting a chat creates a session and an empty CV placeholder."""
    resp = await client.post("/api/chat/start", json={}, headers=auth_headers)
    assert resp.status_code == 200
    data = resp.json()
    assert "session_id" in data
    assert "cv_id" in data
    assert isinstance(data["messages"], list)
    # System prompt filtered out — first visible message is from assistant
    assert data["messages"][0]["role"] == "assistant"


@pytest.mark.asyncio
async def test_start_chat_with_initial_message(client, auth_headers):
    """Starting a chat with an initial_message is accepted."""
    resp = await client.post(
        "/api/chat/start", json={"initial_message": "Hi!"}, headers=auth_headers
    )
    assert resp.status_code == 200
    assert "session_id" in resp.json()


@pytest.mark.asyncio
async def test_start_chat_no_auth(client):
    """Starting a chat without auth returns 401."""
    resp = await client.post("/api/chat/start", json={})
    assert resp.status_code == 401


# ── Send Message ──────────────────────────────────────────────────────────


@pytest.mark.asyncio
@patch(
    "app.routers.chat.chat_with_agent",
    new_callable=AsyncMock,
    return_value=("Great! Tell me about your work experience.", None),
)
async def test_send_message_success(mock_agent, client, auth_headers):
    """Sending a message returns the agent's response."""
    session = await _start_session(client, auth_headers)
    session_id = session["session_id"]

    resp = await client.post(
        "/api/chat/message",
        json={
            "session_id": session_id,
            "message": "I'm a Python developer with 5 years experience.",
        },
        headers=auth_headers,
    )

    assert resp.status_code == 200
    data = resp.json()
    assert "messages" in data
    assert "cv_data" in data
    # The assistant's reply should be in messages
    assistant_msgs = [m for m in data["messages"] if m["role"] == "assistant"]
    assert len(assistant_msgs) >= 1


@pytest.mark.asyncio
@patch(
    "app.routers.chat.chat_with_agent",
    new_callable=AsyncMock,
    return_value=(
        "Got it! I've saved your contact info.",
        {
            "contact_info": {"name": "John Smith", "email": "john@example.com"},
            "skills": ["Python", "Django"],
        },
    ),
)
async def test_send_message_with_cv_tool_call(mock_agent, client, auth_headers):
    """When agent calls update_cv_data tool, CV data is merged and returned."""
    session = await _start_session(client, auth_headers)

    resp = await client.post(
        "/api/chat/message",
        json={
            "session_id": session["session_id"],
            "message": "My name is John Smith, email john@example.com",
        },
        headers=auth_headers,
    )

    assert resp.status_code == 200
    data = resp.json()
    # cv_data should be populated from the tool call
    assert data["cv_data"] is not None
    assert data["cv_data"].get("contact_info", {}).get("name") == "John Smith"


@pytest.mark.asyncio
async def test_send_message_invalid_session(client, auth_headers):
    """Sending a message to a non-existent session returns 404."""
    resp = await client.post(
        "/api/chat/message",
        json={
            "session_id": "nonexistent-session-id",
            "message": "Hello!",
        },
        headers=auth_headers,
    )
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_send_message_wrong_user_session(client, auth_headers, db_session):
    """A user cannot send messages to another user's session — returns 404."""
    from app.auth.security import create_access_token, hash_password
    from app.models.user import User

    # Start session as test_user
    session = await _start_session(client, auth_headers)
    session_id = session["session_id"]

    # Create second user
    other_user = User(
        email="chat_other@example.com",
        hashed_password=hash_password("otherpass123"),
        consent_llm_processing=True,
    )
    db_session.add(other_user)
    await db_session.commit()
    other_token = create_access_token(other_user.id)
    other_headers = {"Authorization": f"Bearer {other_token}"}

    resp = await client.post(
        "/api/chat/message",
        json={
            "session_id": session_id,
            "message": "Can I hijack this session?",
        },
        headers=other_headers,
    )
    assert resp.status_code == 404  # Session not found for this user


@pytest.mark.asyncio
async def test_send_message_no_auth(client, auth_headers):
    """Sending a message without auth returns 401."""
    session = await _start_session(client, auth_headers)
    resp = await client.post(
        "/api/chat/message",
        json={
            "session_id": session["session_id"],
            "message": "Hello!",
        },
    )
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_send_message_missing_fields(client, auth_headers):
    """Sending a message without required fields returns 422."""
    resp = await client.post("/api/chat/message", json={}, headers=auth_headers)
    assert resp.status_code == 422


@pytest.mark.asyncio
@patch(
    "app.routers.chat.chat_with_agent", new_callable=AsyncMock, return_value=("Tell me more.", None)
)
async def test_conversation_history_grows(mock_agent, client, auth_headers):
    """Each message exchange appends to the conversation history."""
    session = await _start_session(client, auth_headers)
    sid = session["session_id"]

    await client.post(
        "/api/chat/message", json={"session_id": sid, "message": "Message 1"}, headers=auth_headers
    )
    resp = await client.post(
        "/api/chat/message", json={"session_id": sid, "message": "Message 2"}, headers=auth_headers
    )

    data = resp.json()
    # messages exclude system prompt; should have assistant greeting + 2 user + 2 assistant
    assert len(data["messages"]) >= 5
