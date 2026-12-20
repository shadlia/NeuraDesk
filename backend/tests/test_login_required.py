"""
Every chat, conversation and memory route needs a login, and a signed-in user
can only reach their own data.

Requests go through the real routes, login check and repositories. Supabase is
replaced by FakeSupabase and the model by a canned answer.
"""

from types import SimpleNamespace

import pytest
from fakes import FakeSupabase
from fastapi import FastAPI
from fastapi.testclient import TestClient

LIA, SAM = "user-lia", "user-sam"
TOKENS = {"lia-token": LIA, "sam-token": SAM}
FACTS = "user_memories"
TS = "2026-12-01T12:00:00+00:00"


def conversation(conversation_id, user_id, title):
    return {
        "id": conversation_id,
        "user_id": user_id,
        "title": title,
        "is_favorite": False,
        "is_archived": False,
        "created_at": TS,
        "updated_at": TS,
    }


def message(message_id, conversation_id, role, content):
    return {
        "id": message_id,
        "conversation_id": conversation_id,
        "role": role,
        "content": content,
        "created_at": TS,
    }


def fact(fact_id, user_id, key, value):
    return {
        "id": fact_id,
        "user_id": user_id,
        "category": "personal",
        "importance": 0.8,
        "key": key,
        "value": value,
        "context": None,
        "created_at": TS,
        "updated_at": TS,
    }


class FakeMemoryManager:
    """Chat without the memory pipeline, which needs the embedding model."""

    async def get_user_profile(self, user_id):
        return {"personal": [], "preferences": [], "projects": []}

    async def get_relevant_memories(self, user_id, query):
        return []

    async def process_query(self, *args):
        return None


@pytest.fixture
def env(monkeypatch):
    monkeypatch.setenv("SUPABASE_URL", "http://localhost:54321")
    monkeypatch.setenv("SUPABASE_SERVICE_KEY", "test-key")
    monkeypatch.setenv("MEMORY_TABLE", FACTS)

    from app.api.v1 import chat, conversations, memory
    from app.database.client import supabase_client
    from app.services import chat_service

    db = FakeSupabase(
        {
            "conversations": [
                conversation("conv-lia", LIA, "Lia's plans"),
                conversation("conv-sam", SAM, "Sam's secrets"),
            ],
            "messages": [
                message("m1", "conv-lia", "user", "hello from Lia"),
                message("m2", "conv-sam", "user", "hello from Sam"),
            ],
            FACTS: [
                fact("fact-lia", LIA, "name", "Lia"),
                fact("fact-sam", SAM, "name", "Sam"),
            ],
        },
        TOKENS,
    )
    monkeypatch.setattr(supabase_client, "_client", db)
    monkeypatch.setattr(chat_service, "MemoryManager", FakeMemoryManager)
    monkeypatch.setattr(chat_service, "ai_response", lambda *args, **kwargs: "Hi there!")

    app = FastAPI()
    app.include_router(chat.router, prefix="/api/v1")
    app.include_router(conversations.router, prefix="/api/v1/conversations")
    app.include_router(memory.router, prefix="/api/v1/memory")
    return SimpleNamespace(client=TestClient(app), db=db)


def call(env, method, path, token=None, **kwargs):
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    return env.client.request(method, f"/api/v1{path}", headers=headers, **kwargs)


ALL_ROUTES = [
    ("POST", "/chat", {"json": {"message": "hi"}}),
    ("GET", "/conversations", {}),
    ("GET", "/conversations/conv-lia", {}),
    ("GET", "/conversations/conv-lia/messages", {}),
    ("PATCH", "/conversations/conv-lia", {"json": {"title": "x"}}),
    ("DELETE", "/conversations/conv-lia", {}),
    ("GET", "/memory", {}),
    ("DELETE", "/memory/fact-lia", {}),
]


@pytest.mark.parametrize("token", [None, "made-up-token"])
@pytest.mark.parametrize("method, path, kwargs", ALL_ROUTES)
def test_without_a_valid_login_nothing_is_read_or_changed(env, method, path, kwargs, token):
    res = call(env, method, path, token, **kwargs)
    assert res.status_code == 401
    assert env.db.queries == 0


def test_lists_only_show_the_signed_in_users_data(env):
    conversations = call(env, "GET", "/conversations", "lia-token").json()
    assert [c["id"] for c in conversations] == ["conv-lia"]

    memories = call(env, "GET", "/memory", "lia-token").json()
    assert [m["id"] for m in memories] == ["fact-lia"]


def test_owner_can_read_rename_favorite_and_delete_a_conversation(env):
    assert call(env, "GET", "/conversations/conv-lia", "lia-token").json()["title"] == "Lia's plans"

    messages = call(env, "GET", "/conversations/conv-lia/messages", "lia-token").json()
    assert [m["content"] for m in messages] == ["hello from Lia"]

    update = {"title": "Renamed", "is_favourite": True}
    assert (
        call(env, "PATCH", "/conversations/conv-lia", "lia-token", json=update).status_code == 200
    )
    details = call(env, "GET", "/conversations/conv-lia", "lia-token").json()
    assert (details["title"], details["is_favourite"]) == ("Renamed", True)

    assert call(env, "DELETE", "/conversations/conv-lia", "lia-token").status_code == 200
    assert call(env, "GET", "/conversations", "lia-token").json() == []


@pytest.mark.parametrize(
    "method, path, kwargs",
    [
        ("GET", "/conversations/conv-sam", {}),
        ("GET", "/conversations/conv-sam/messages", {}),
        ("PATCH", "/conversations/conv-sam", {"json": {"title": "hacked"}}),
        ("DELETE", "/conversations/conv-sam", {}),
        ("POST", "/chat", {"json": {"message": "hi", "conversation_id": "conv-sam"}}),
        ("DELETE", "/memory/fact-sam", {}),
        ("GET", "/conversations/does-not-exist", {}),
    ],
)
def test_someone_elses_data_looks_like_it_does_not_exist(env, method, path, kwargs):
    before = {name: [dict(r) for r in rows] for name, rows in env.db.tables.items()}

    res = call(env, method, path, "lia-token", **kwargs)

    assert res.status_code == 404
    assert env.db.tables == before  # nothing was changed or added


def test_user_id_in_the_request_is_ignored(env):
    res = call(env, "GET", "/memory", "lia-token", params={"user_id": SAM})
    assert [m["id"] for m in res.json()] == ["fact-lia"]

    res = call(env, "POST", "/chat", "lia-token", json={"message": "hi", "user_id": SAM})
    new_conversation = env.db.tables["conversations"][-1]
    assert res.status_code == 200
    assert new_conversation["user_id"] == LIA


def test_chat_starts_a_conversation_then_continues_it(env):
    first = call(env, "POST", "/chat", "lia-token", json={"message": "Plan my week"}).json()
    assert first["answer"] == "Hi there!"
    assert first["title"] == "Plan my week"

    conversation_id = first["conversation_id"]
    second = call(
        env,
        "POST",
        "/chat",
        "lia-token",
        json={"message": "And the weekend", "conversation_id": conversation_id},
    ).json()
    assert second["conversation_id"] == conversation_id
    assert second["title"] is None

    messages = call(env, "GET", f"/conversations/{conversation_id}/messages", "lia-token").json()
    assert [(m["role"], m["content"]) for m in messages] == [
        ("user", "Plan my week"),
        ("assistant", "Hi there!"),
        ("user", "And the weekend"),
        ("assistant", "Hi there!"),
    ]


def test_owner_can_delete_their_own_memory(env):
    assert call(env, "DELETE", "/memory/fact-lia", "lia-token").status_code == 200
    assert call(env, "GET", "/memory", "lia-token").json() == []
    assert len(env.db.tables[FACTS]) == 1  # Sam's fact is untouched
