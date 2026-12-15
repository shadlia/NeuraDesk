"""
Proof-of-work generator: turns stored memories into a recap, review notes,
CV bullets or a LinkedIn post.

Pipeline:
    1. Collect evidence  - milestones, projects and skills in the time range.
    2. Generate          - one LLM call; every line must cite evidence numbers.
    3. Check grounding   - drop lines whose citations are missing or invalid.

Step 3 is what keeps the draft "built only from stored memories": a line that
cannot point at a real memory from the range never reaches the user.
"""

import json
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta

from fastapi.concurrency import run_in_threadpool

from app.schemas.memory import MemoryFact, MemoryType
from app.schemas.proof_of_work import (
    ProofOfWorkDraft,
    ProofOfWorkFormat,
    ProofOfWorkItem,
    ProofOfWorkSource,
)
from app.utils import fact_keys

MAX_EVIDENCE = 60
MAX_CONTEXT_CHARS = 300
EVIDENCE_CATEGORIES = [
    MemoryType.PROJECT,
    MemoryType.PROJECT_MILESTONE,
    MemoryType.PERSONAL,
    MemoryType.PREFERENCE,
]

SYSTEM_PROMPT = """You turn a person's logged work into a polished draft, written in the first person.

You get a numbered list of EVIDENCE: things this person actually did or learned.
Lines marked "background" describe a project so you understand it; they are not new work.

Rules:
- Use ONLY the evidence. Never add employers, numbers, dates, tools, results or praise that are not in it.
- If the evidence is thin, write a short draft. Do not pad.
- Every item must list the evidence numbers it is based on, and at least one of them must not be background.
- Merge related evidence into one item instead of repeating it.
- Plain text only. No markdown, no emojis, no hashtags unless the format asks for them.

{format_instructions}

Respond ONLY with valid JSON in this shape:
{{"title": "short title", "items": [{{"text": "...", "sources": [1, 2]}}]}}"""

FORMAT_INSTRUCTIONS = {
    ProofOfWorkFormat.WEEKLY_RECAP: (
        "FORMAT: recap of the period. 3 to 7 items, one sentence each, most important first. "
        "Start each with a past-tense verb (Shipped, Fixed, Learned)."
    ),
    ProofOfWorkFormat.REVIEW_NOTES: (
        "FORMAT: notes for a performance review. 3 to 6 items. Each item is one or two sentences: "
        "what was done, then why it mattered if the evidence says so. Group by project where possible."
    ),
    ProofOfWorkFormat.CV_BULLETS: (
        "FORMAT: CV bullet points. 3 to 6 items, each one line, starting with a strong action verb, "
        "naming the project and the skills used when the evidence gives them. No 'I'."
    ),
    ProofOfWorkFormat.LINKEDIN_POST: (
        "FORMAT: a LinkedIn post. Each item is one short paragraph: an opening line, then 2 to 4 "
        "paragraphs on what was built or learned, then a closing line. Humble, specific tone. "
        "The last item may be up to 3 hashtags taken from the skills or projects in the evidence."
    ),
}

DEFAULT_TITLES = {
    ProofOfWorkFormat.WEEKLY_RECAP: "Recap",
    ProofOfWorkFormat.REVIEW_NOTES: "Performance review notes",
    ProofOfWorkFormat.CV_BULLETS: "CV bullets",
    ProofOfWorkFormat.LINKEDIN_POST: "LinkedIn post",
}


class ProofOfWorkGenerationError(Exception):
    """The model did not return a usable draft."""


@dataclass
class Evidence:
    fact: MemoryFact
    kind: str  # "milestone" | "project" | "skill"
    background: bool = False  # context only: an older project that in-range milestones belong to

    @property
    def happened_on(self) -> date | None:
        ts = self.fact.updated_at if self.kind == "skill" else self.fact.created_at
        ts = ts or self.fact.created_at
        return ts.date() if ts else None

    def to_source(self) -> ProofOfWorkSource:
        return ProofOfWorkSource(
            fact_id=self.fact.id,
            kind=self.kind,
            project=fact_keys.project_name(self.fact),
            value=self.fact.value,
            happened_on=self.happened_on,
        )


def _default_llm(system_prompt: str, user_content: str) -> str:
    # Imported lazily: the LLM stack is heavy and needs API keys at import time.
    from app.ai.llm import LLMService, _llm_service

    return _llm_service.invoke_with_system_prompt(
        system_prompt=system_prompt,
        user_content=user_content,
        trace_name="proof_of_work",
        model_id=LLMService.CLASSIFICATION_MODEL,  # the model already used for JSON output
    )


class ProofOfWorkService:
    def __init__(self, repository=None, llm: Callable[[str, str], str] | None = None):
        if repository is None:
            from app.database.repositories.memory import MemoryRepository

            repository = MemoryRepository()
        self.repository = repository
        self.llm = llm or _default_llm

    async def generate(
        self,
        user_id: str,
        output_format: ProofOfWorkFormat,
        start_date: date | None = None,
        end_date: date | None = None,
    ) -> ProofOfWorkDraft:
        facts = await self.repository.get_facts_by_categories(user_id, EVIDENCE_CATEGORIES)
        evidence = select_evidence(facts, start_date, end_date)

        if not any(not e.background for e in evidence):
            # Nothing was remembered in this range: say so instead of inventing a draft.
            return ProofOfWorkDraft(
                format=output_format,
                title=DEFAULT_TITLES[output_format],
                items=[],
                text="",
                memories_used=0,
                dropped_items=0,
            )

        system_prompt = SYSTEM_PROMPT.format(format_instructions=FORMAT_INSTRUCTIONS[output_format])
        user_content = build_user_content(evidence, start_date, end_date)

        try:
            raw = await run_in_threadpool(self.llm, system_prompt, user_content)
        except Exception as e:
            raise ProofOfWorkGenerationError(f"The model call failed: {e}") from e

        title, items, dropped = parse_and_ground(raw, evidence)
        if not items:
            raise ProofOfWorkGenerationError(
                "The model did not produce a draft backed by your memories. Please try again."
            )

        return ProofOfWorkDraft(
            format=output_format,
            title=title or DEFAULT_TITLES[output_format],
            items=items,
            text=render_text(output_format, items),
            memories_used=len(evidence),
            dropped_items=dropped,
        )


# ── Step 1: evidence ─────────────────────────────────────────────────


def _as_utc(ts: datetime | None) -> datetime | None:
    if ts is None:
        return None
    return ts.replace(tzinfo=UTC) if ts.tzinfo is None else ts.astimezone(UTC)


def _in_range(ts: datetime | None, start_date: date | None, end_date: date | None) -> bool:
    ts = _as_utc(ts)
    if ts is None:
        # Undated facts only count when the user did not ask for a specific range.
        return start_date is None and end_date is None
    if start_date and ts < datetime.combine(start_date, time.min, tzinfo=UTC):
        return False
    if end_date and ts >= datetime.combine(end_date + timedelta(days=1), time.min, tzinfo=UTC):
        return False
    return True


def select_evidence(
    facts: list[MemoryFact], start_date: date | None, end_date: date | None
) -> list[Evidence]:
    """
    Pick the memories a draft may be built from.

    - Milestones and projects count by when they were first saved.
    - Skills count by when they were last updated.
    - A project older than the range is kept as background if a milestone in the
      range belongs to it, so the model knows what the project is.
    """
    evidence: list[Evidence] = []
    older_projects: dict[str, MemoryFact] = {}

    for fact in facts:
        if fact_keys.is_milestone(fact):
            if _in_range(fact.created_at, start_date, end_date):
                evidence.append(Evidence(fact, "milestone"))
        elif fact_keys.is_project(fact):
            if _in_range(fact.created_at, start_date, end_date):
                evidence.append(Evidence(fact, "project"))
            else:
                slug = fact_keys.project_slug(fact)
                if slug:
                    older_projects.setdefault(slug, fact)
        elif fact_keys.is_skill(fact):
            if _in_range(fact.updated_at or fact.created_at, start_date, end_date):
                evidence.append(Evidence(fact, "skill"))

    # Keep the prompt bounded: most important first, then most recent.
    evidence.sort(
        key=lambda e: (e.fact.importance, e.happened_on or date.min),
        reverse=True,
    )
    evidence = evidence[:MAX_EVIDENCE]

    slugs_in_use = {fact_keys.project_slug(e.fact) for e in evidence if e.kind == "milestone"} - {
        fact_keys.project_slug(e.fact) for e in evidence if e.kind == "project"
    }
    for slug in sorted(s for s in slugs_in_use if s in older_projects):
        evidence.append(Evidence(older_projects[slug], "project", background=True))

    # Read chronologically, background first.
    evidence.sort(key=lambda e: (not e.background, e.happened_on or date.min))
    return evidence


# ── Step 2: prompt ───────────────────────────────────────────────────


def build_user_content(
    evidence: list[Evidence], start_date: date | None, end_date: date | None
) -> str:
    lines = []
    for number, e in enumerate(evidence, start=1):
        parts = [f"[{number}]"]
        if e.background:
            parts.append("background")
        elif e.happened_on:
            parts.append(e.happened_on.isoformat())
        parts.append(e.kind)
        project = fact_keys.project_name(e.fact)
        if project:
            parts.append(f"project: {project}")
        if e.kind == "skill":
            parts.append(f"{e.fact.key}: {e.fact.value}")
        else:
            parts.append(e.fact.value)
        line = " | ".join(parts)

        # The user's own words when the memory was saved add detail the short value lacks.
        said = (e.fact.context or "").removeprefix("Q:").strip()
        if said and not e.background:
            line += f' | they said: "{said[:MAX_CONTEXT_CHARS]}"'
        lines.append(line)

    period = f"{start_date or 'the beginning'} to {end_date or 'today'}"
    return f"PERIOD: {period}\n\nEVIDENCE:\n" + "\n".join(lines)


# ── Step 3: grounding check ──────────────────────────────────────────


def _to_number(value) -> int | None:
    """Accept 3, "3" and "[3]" as a citation; anything else is not one."""
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, str):
        digits = value.strip().strip("[]").strip()
        return int(digits) if digits.isdigit() else None
    return None


def parse_and_ground(raw: str, evidence: list[Evidence]) -> tuple[str, list[ProofOfWorkItem], int]:
    """
    Parse the model output and keep only the lines backed by evidence.

    Returns (title, kept items, number of dropped lines).
    Raises ProofOfWorkGenerationError if the output is not the expected JSON.
    """
    start, end = raw.find("{"), raw.rfind("}")
    if start == -1 or end <= start:
        raise ProofOfWorkGenerationError(
            "The model returned an unreadable draft. Please try again."
        )
    try:
        data = json.loads(raw[start : end + 1])
    except json.JSONDecodeError as e:
        raise ProofOfWorkGenerationError(
            "The model returned an unreadable draft. Please try again."
        ) from e

    raw_items = data.get("items") if isinstance(data, dict) else None
    if not isinstance(raw_items, list):
        raise ProofOfWorkGenerationError(
            "The model returned an unreadable draft. Please try again."
        )

    title = data.get("title")
    title = title.strip() if isinstance(title, str) else ""

    items: list[ProofOfWorkItem] = []
    dropped = 0
    for raw_item in raw_items:
        if not isinstance(raw_item, dict):
            dropped += 1
            continue
        text = raw_item.get("text")
        cited = raw_item.get("sources")
        if not isinstance(text, str) or not text.strip() or not isinstance(cited, list):
            dropped += 1
            continue

        numbers = dict.fromkeys(n for n in map(_to_number, cited) if n is not None)
        sources = [evidence[n - 1] for n in numbers if 1 <= n <= len(evidence)]
        # A line must rest on at least one real memory from the range itself.
        if not any(not s.background for s in sources):
            dropped += 1
            continue

        items.append(ProofOfWorkItem(text=text.strip(), sources=[s.to_source() for s in sources]))

    return title, items, dropped


def render_text(output_format: ProofOfWorkFormat, items: list[ProofOfWorkItem]) -> str:
    """The draft as plain text, ready to paste."""
    if output_format == ProofOfWorkFormat.LINKEDIN_POST:
        return "\n\n".join(item.text for item in items)
    return "\n".join(f"- {item.text}" for item in items)
