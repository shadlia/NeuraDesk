import json
from datetime import UTC, date, datetime

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.deps import get_current_user_id
from app.api.v1 import proof_of_work as pow_api
from app.schemas.memory import MemoryFact, MemoryType
from app.schemas.proof_of_work import ProofOfWorkFormat
from app.services.proof_of_work_service import (
    ProofOfWorkGenerationError,
    ProofOfWorkService,
    build_user_content,
    parse_and_ground,
    select_evidence,
)
from app.utils import fact_keys


def fact(key, value, category, day, fact_id=None, importance=0.7, context=None):
    ts = datetime(2026, 12, day, 12, 0, tzinfo=UTC)
    return MemoryFact(
        id=fact_id or key,
        user_id="user-1",
        category=category,
        importance=importance,
        key=key,
        value=value,
        context=context,
        created_at=ts,
        updated_at=ts,
    )


FACTS = [
    fact("project_neuradesk", "AI workspace that remembers my work", MemoryType.PROJECT, 1),
    fact(
        "project_neuradesk_milestone_2026-12-10_4821",
        "Shipped vector memory search",
        MemoryType.PROJECT_MILESTONE,
        10,
        context="Q: I finally shipped vector memory search with pgvector today",
    ),
    fact(
        "project_neuradesk_milestone_2026-12-03_1111",
        "Set up Langfuse tracing",
        MemoryType.PROJECT_MILESTONE,
        3,
    ),
    fact("skill_python", "Python", MemoryType.PREFERENCE, 11),
    fact("name", "Lia", MemoryType.PERSONAL, 11),
    fact("preference_theme", "dark mode", MemoryType.PREFERENCE, 11),
]


class FakeRepo:
    def __init__(self, facts):
        self.facts = facts
        self.asked_for = None

    async def get_facts_by_categories(self, user_id, categories, limit=1000):
        self.asked_for = user_id
        return self.facts


# ── fact keys ────────────────────────────────────────────────────────


def test_project_name_is_read_from_milestone_and_project_keys():
    assert fact_keys.project_name(FACTS[0]) == "Neuradesk"
    assert fact_keys.project_name(FACTS[1]) == "Neuradesk"
    assert fact_keys.project_name(FACTS[3]) is None


def test_only_skill_like_personal_facts_count_as_skills():
    assert fact_keys.is_skill(FACTS[3])
    assert not fact_keys.is_skill(FACTS[4])  # name
    assert not fact_keys.is_skill(FACTS[5])  # theme preference


# ── evidence selection ───────────────────────────────────────────────


def test_range_keeps_only_memories_inside_it():
    evidence = select_evidence(FACTS, date(2026, 12, 8), date(2026, 12, 14))
    in_range = [e.fact.key for e in evidence if not e.background]
    assert in_range == ["project_neuradesk_milestone_2026-12-10_4821", "skill_python"]


def test_older_project_is_kept_as_background_for_its_milestones():
    evidence = select_evidence(FACTS, date(2026, 12, 8), date(2026, 12, 14))
    background = [e.fact.key for e in evidence if e.background]
    assert background == ["project_neuradesk"]
    assert evidence[0].background  # background is listed first


def test_end_date_is_inclusive():
    evidence = select_evidence(FACTS, date(2026, 12, 10), date(2026, 12, 10))
    assert [e.kind for e in evidence if not e.background] == ["milestone"]


def test_no_range_uses_everything_relevant():
    evidence = select_evidence(FACTS, None, None)
    assert {e.kind for e in evidence} == {"project", "milestone", "skill"}
    assert not any(e.background for e in evidence)
    assert len(evidence) == 4  # name and theme are never evidence


def test_prompt_numbers_evidence_and_includes_users_words():
    evidence = select_evidence(FACTS, date(2026, 12, 8), date(2026, 12, 14))
    content = build_user_content(evidence, date(2026, 12, 8), date(2026, 12, 14))
    assert "[1] | background | project | project: Neuradesk" in content
    assert (
        "[2] | 2026-12-10 | milestone | project: Neuradesk | Shipped vector memory search"
        in content
    )
    assert 'they said: "I finally shipped vector memory search with pgvector today"' in content


# ── grounding check ──────────────────────────────────────────────────


def test_lines_without_valid_citations_are_dropped():
    evidence = select_evidence(FACTS, date(2026, 12, 8), date(2026, 12, 14))
    raw = json.dumps(
        {
            "title": "My week",
            "items": [
                {"text": "Shipped vector memory search.", "sources": [2]},
                {"text": "Won an award.", "sources": []},
                {"text": "Led a team of 12.", "sources": [99]},
                {"text": "NeuraDesk is an AI workspace.", "sources": [1]},  # background only
                {"text": "Used Python.", "sources": ["[3]", 2, 2]},
                {"text": "No sources key"},
            ],
        }
    )
    title, items, dropped = parse_and_ground(f"Here you go:\n{raw}", evidence)
    assert title == "My week"
    assert [i.text for i in items] == ["Shipped vector memory search.", "Used Python."]
    assert dropped == 4
    assert [s.kind for s in items[1].sources] == ["skill", "milestone"]
    assert items[0].sources[0].project == "Neuradesk"
    assert items[0].sources[0].happened_on == date(2026, 12, 10)


@pytest.mark.parametrize("raw", ["sorry, I can't", "{not json}", '{"items": "nope"}', "[1, 2]"])
def test_unreadable_output_raises(raw):
    with pytest.raises(ProofOfWorkGenerationError):
        parse_and_ground(raw, select_evidence(FACTS, None, None))


# ── service ──────────────────────────────────────────────────────────


async def test_empty_range_returns_empty_draft_without_calling_the_model():
    def llm(system, user):
        raise AssertionError("model must not be called")

    service = ProofOfWorkService(repository=FakeRepo(FACTS), llm=llm)
    draft = await service.generate(
        "user-1", ProofOfWorkFormat.CV_BULLETS, date(2025, 1, 1), date(2025, 1, 31)
    )
    assert draft.items == [] and draft.text == "" and draft.memories_used == 0


async def test_generate_builds_a_grounded_draft():
    seen = {}

    def llm(system, user):
        seen["system"], seen["user"] = system, user
        return json.dumps(
            {
                "title": "Week of Dec 8",
                "items": [
                    {"text": "Shipped vector memory search for NeuraDesk.", "sources": [1, 2]},
                    {"text": "Made something up.", "sources": []},
                ],
            }
        )

    repo = FakeRepo(FACTS)
    service = ProofOfWorkService(repository=repo, llm=llm)
    draft = await service.generate(
        "user-1", ProofOfWorkFormat.WEEKLY_RECAP, date(2026, 12, 8), date(2026, 12, 14)
    )
    assert repo.asked_for == "user-1"
    assert "recap of the period" in seen["system"]
    assert draft.title == "Week of Dec 8"
    assert draft.text == "- Shipped vector memory search for NeuraDesk."
    assert draft.dropped_items == 1
    assert draft.memories_used == 3


async def test_draft_with_no_grounded_lines_is_an_error():
    service = ProofOfWorkService(
        repository=FakeRepo(FACTS),
        llm=lambda s, u: '{"title": "x", "items": [{"text": "Invented.", "sources": []}]}',
    )
    with pytest.raises(ProofOfWorkGenerationError):
        await service.generate("user-1", ProofOfWorkFormat.LINKEDIN_POST)


# ── endpoint ─────────────────────────────────────────────────────────


def make_app(service):
    app = FastAPI()
    app.include_router(pow_api.router, prefix="/api/v1/proof-of-work")
    app.dependency_overrides[pow_api.get_proof_of_work_service] = lambda: service
    return app


def test_endpoint_rejects_requests_without_a_login_token():
    app = make_app(ProofOfWorkService(repository=FakeRepo(FACTS), llm=lambda s, u: "{}"))
    res = TestClient(app).post("/api/v1/proof-of-work/generate", json={"format": "cv_bullets"})
    assert res.status_code == 401


def test_endpoint_uses_the_token_user_and_ignores_a_user_id_in_the_body():
    repo = FakeRepo(FACTS)
    llm = lambda s, u: '{"title": "CV", "items": [{"text": "Built search.", "sources": [2]}]}'  # noqa: E731
    app = make_app(ProofOfWorkService(repository=repo, llm=llm))
    app.dependency_overrides[get_current_user_id] = lambda: "user-from-token"

    res = TestClient(app).post(
        "/api/v1/proof-of-work/generate",
        json={"format": "cv_bullets", "user_id": "someone-else"},
    )
    assert res.status_code == 200
    assert repo.asked_for == "user-from-token"
    assert res.json()["items"][0]["text"] == "Built search."


def test_endpoint_rejects_a_backwards_range():
    app = make_app(ProofOfWorkService(repository=FakeRepo(FACTS), llm=lambda s, u: "{}"))
    app.dependency_overrides[get_current_user_id] = lambda: "user-1"
    res = TestClient(app).post(
        "/api/v1/proof-of-work/generate",
        json={"format": "cv_bullets", "start_date": "2026-12-14", "end_date": "2026-12-01"},
    )
    assert res.status_code == 422
