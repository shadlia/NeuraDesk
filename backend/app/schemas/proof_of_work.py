from datetime import date
from enum import StrEnum

from pydantic import BaseModel, model_validator


class ProofOfWorkFormat(StrEnum):
    WEEKLY_RECAP = "weekly_recap"
    REVIEW_NOTES = "review_notes"
    CV_BULLETS = "cv_bullets"
    LINKEDIN_POST = "linkedin_post"


class ProofOfWorkRequest(BaseModel):
    """What to generate. The user is taken from the login token, never from the body."""

    format: ProofOfWorkFormat
    start_date: date | None = None  # inclusive; None = from the beginning
    end_date: date | None = None  # inclusive; None = until now

    @model_validator(mode="after")
    def _check_range(self):
        if self.start_date and self.end_date and self.start_date > self.end_date:
            raise ValueError("start_date must be on or before end_date")
        return self


class ProofOfWorkSource(BaseModel):
    """A stored memory that a line of the draft is based on."""

    fact_id: str | None = None
    kind: str  # "milestone" | "project" | "skill"
    project: str | None = None
    value: str
    happened_on: date | None = None


class ProofOfWorkItem(BaseModel):
    text: str
    sources: list[ProofOfWorkSource]


class ProofOfWorkDraft(BaseModel):
    format: ProofOfWorkFormat
    title: str
    items: list[ProofOfWorkItem]
    text: str  # the whole draft as plain text, ready to copy
    memories_used: int  # how many memories were given to the model
    dropped_items: int  # lines removed because they did not cite a stored memory
