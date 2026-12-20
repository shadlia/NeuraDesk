from fastapi import APIRouter, HTTPException

from app.database.repositories.memory import MemoryRepository
from app.schemas.memory import MemoryFact, MemoryType

router = APIRouter()


@router.get("/{user_id}", response_model=list[MemoryFact])
async def get_memories(user_id: str, category: MemoryType | None = None):
    """A user's stored facts, optionally only one category."""
    return await MemoryRepository().get_facts(user_id, category=category, limit=100)


@router.delete("/{fact_id}")
async def delete_memory(fact_id: str, user_id: str):
    """Delete one of the user's facts."""
    deleted = await MemoryRepository().delete_fact(fact_id, user_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Fact not found or not owned by user")
    return {"status": "success"}
