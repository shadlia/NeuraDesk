"""
Integration tests: one HTTP request goes through the real endpoint, the real
login check, the real repository query and the real generator.

Only the two outside services are replaced:
    - Supabase (database + login)  -> FakeSupabase, an in-memory copy
    - the language model           -> a function that returns canned JSON

At the bottom there is one live test that uses the real services. It is skipped
unless you ask for it (see `test_live_generate`).
"""

import json
import os
import re
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

TABLE = "memory_facts"
LIA, SAM = "user-lia", "user-sam"
TOKENS = {"lia-token": LIA, "sam-token": SAM}


def row(user_id, key, value, category, day):
    """A row exactly as Supabase returns it: plain dict, timestamps as strings."""
    ts = f"2026-12-{day:02d}T12:00:00+00:00"
    return {
        "id": f"{user_id}:{key}",
        "user_id": user_id,
        "category": category,
        "importance": 0.7,
        "key": key,
        "value": value,
        "context": None,
        "created_at": ts,
        "updated_at": ts,
    }


ROWS = [
    row(LIA, "project_neuradesk", "AI workspace that remembers my work", "project", 1),
    row(
        LIA,
        "project_neuradesk_milestone_2026-12-10_4821",
        "Shipped vector memory search",
        "project_milestone",
        10,
    ),
    row(LIA, "skill_python", "Python", "preference", 11),
    row(LIA, "preference_theme", "dark mode", "preference", 11),
    row(
        SAM,
        "project_secret_milestone_2026-12-10_1",
        "Sam's private launch",
        "project_milestone",
        10,
    ),
]


class FakeQuery:
    """The small part of the Supabase query builder the repository uses."""

    def __init__(self, db, table):
        self.db, self.table = db, table
        self.filters = []
        self.max_rows = None
        self.newest_first = False

    def select(self, _columns):
        return self

    def eq(self, column, value):
        self.filters.append(lambda r: r[column] == value)
        return self

    def in_(self, column, values):
        self.filters.append(lambda r: r[column] in values)
        return self

    def order(self, column, desc=False):
        assert column == "created_at"
        self.newest_first = desc
        return self

    def limit(self, n):
        self.max_rows = n
        return self

    def execute(self):
        self.db.queries += 1
        rows = [r for r in self.db.tables[self.table] if all(f(r) for f in self.filters)]
        rows.sort(key=lambda r: r["created_at"], reverse=self.newest_first)
        return SimpleNamespace(data=rows[: self.max_rows])


class FakeSupabase:
    def __init__(self, rows):
        self.tables = {TABLE: rows}
        self.queries = 0
        self.auth = SimpleNamespace(get_user=self._get_user)

    def table(self, name):
        return FakeQuery(self, name)

    def _get_user(self, jwt):
        if jwt not in TOKENS:
            raise ValueError("invalid JWT")  # the real client raises on a bad token too
        return SimpleNamespace(user=SimpleNamespace(id=TOKENS[jwt]))


class FakeModel:
    """Stands in for the language model. Records what it was asked."""

    def __init__(self):
        self.calls = []
        self.reply = None  # set a string to force a specific answer

    def __call__(self, system_prompt, user_content):
        self.calls.append((system_prompt, user_content))
        if self.reply is not None:
            return self.reply
        # Behave like a decent model: write one line per dated evidence line and cite it,
        # then misbehave once by inventing a line with no source.
        items = [
            {"text": f"Did: {text}", "sources": [int(number)]}
            for number, text in re.findall(
                r"^\[(\d+)\] \| \d{4}-\d\d-\d\d \| .* \| (.+)$", user_content, re.M
            )
        ]
        items.append({"text": "Won employee of the year.", "sources": []})
        return json.dumps({"title": "My draft", "items": items})


@pytest.fixture
def env(monkeypatch):
    """The real backend wired to the fake Supabase and the fake model."""
    monkeypatch.setenv("SUPABASE_URL", "http://localhost:54321")
    monkeypatch.setenv("SUPABASE_SERVICE_KEY", "test-key")
    monkeypatch.setenv("MEMEORY_TABLE", TABLE)

    from app.api.v1 import proof_of_work as api
    from app.database.client import supabase_client
    from app.services import proof_of_work_service

    db = FakeSupabase(list(ROWS))
    model = FakeModel()
    monkeypatch.setattr(supabase_client, "_client", db)
    monkeypatch.setattr(proof_of_work_service, "_default_llm", model)

    app = FastAPI()
    app.include_router(api.router, prefix="/api/v1/proof-of-work")
    return SimpleNamespace(client=TestClient(app), db=db, model=model)


def generate(env, token=None, **body):
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    return env.client.post("/api/v1/proof-of-work/generate", json=body, headers=headers)


WEEK = {"start_date": "2026-12-08", "end_date": "2026-12-14"}


def test_signed_in_user_gets_a_draft_from_their_own_memories(env):
    res = generate(env, "lia-token", format="weekly_recap", **WEEK)

    assert res.status_code == 200
    draft = res.json()
    # The invented line is gone; the two real ones stay.
    assert draft["text"] == "- Did: Shipped vector memory search\n- Did: skill_python: Python"
    assert draft["dropped_items"] == 1
    assert draft["memories_used"] == 3  # milestone + skill + the older project as background
    source = draft["items"][0]["sources"][0]
    assert source == {
        "fact_id": f"{LIA}:project_neuradesk_milestone_2026-12-10_4821",
        "kind": "milestone",
        "project": "Neuradesk",
        "value": "Shipped vector memory search",
        "happened_on": "2026-12-10",
    }


def test_the_model_only_ever_sees_the_signed_in_users_memories(env):
    generate(env, "lia-token", format="cv_bullets")  # all time
    _, user_content = env.model.calls[0]
    assert "Shipped vector memory search" in user_content
    assert "Sam" not in user_content  # another user's row
    assert "dark mode" not in user_content  # not a milestone, project or skill

    # A user id in the body does not switch accounts.
    env.model.calls.clear()
    generate(env, "lia-token", format="cv_bullets", user_id=SAM)
    assert "Sam" not in env.model.calls[0][1]

    # Sam's own token does get Sam's data.
    env.model.calls.clear()
    generate(env, "sam-token", format="cv_bullets")
    assert "Sam's private launch" in env.model.calls[0][1]


def test_format_changes_the_instructions_and_the_layout(env):
    recap = generate(env, "lia-token", format="weekly_recap", **WEEK).json()
    post = generate(env, "lia-token", format="linkedin_post", **WEEK).json()

    assert "recap of the period" in env.model.calls[0][0]
    assert "LinkedIn post" in env.model.calls[1][0]
    assert recap["text"].startswith("- ")
    assert "\n\n" in post["text"] and not post["text"].startswith("- ")


@pytest.mark.parametrize("token", [None, "made-up-token"])
def test_without_a_valid_login_nothing_is_read(env, token):
    res = generate(env, token, format="weekly_recap")
    assert res.status_code == 401
    assert env.db.queries == 0
    assert env.model.calls == []


def test_a_range_with_no_memories_returns_an_empty_draft_and_skips_the_model(env):
    res = generate(
        env, "lia-token", format="review_notes", start_date="2025-01-01", end_date="2025-01-31"
    )
    assert res.status_code == 200
    assert res.json()["items"] == []
    assert env.model.calls == []


@pytest.mark.parametrize("reply", ["Sorry, I can't help with that.", '{"title": "x", "items": []}'])
def test_a_useless_model_answer_becomes_a_clear_error(env, reply):
    env.model.reply = reply
    res = generate(env, "lia-token", format="weekly_recap", **WEEK)
    assert res.status_code == 502
    assert "try again" in res.json()["detail"].lower()


# ── Live test: real Supabase, real model ─────────────────────────────
#
#   cd backend
#   POW_LIVE_TOKEN=<your Supabase access token> pytest -k live -s
#
# Needs the normal backend .env. To get a token: sign in to the app, then in the
# browser console run
#   JSON.parse(localStorage.getItem(Object.keys(localStorage).find(k => k.endsWith("-auth-token")))).access_token


@pytest.mark.skipif(
    not os.getenv("POW_LIVE_TOKEN"), reason="set POW_LIVE_TOKEN to run against real services"
)
def test_live_generate():
    from app.main import app

    client = TestClient(app)
    path = "/api/v1/proof-of-work/generate"

    assert client.post(path, json={"format": "weekly_recap"}).status_code == 401

    res = client.post(
        path,
        json={"format": "cv_bullets"},
        headers={"Authorization": f"Bearer {os.environ['POW_LIVE_TOKEN']}"},
    )
    assert res.status_code == 200, res.text
    draft = res.json()
    print(f"\n{draft['title']}\n{draft['text']}\n(dropped {draft['dropped_items']})")
    for item in draft["items"]:
        assert item["sources"], "every line must point at a saved memory"
