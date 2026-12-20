"""Memory routes. All of them require a login and only touch the caller's own facts."""

from fastapi import APIRouter, Depends, HTTPException

from app.api.deps import get_current_user_id
from app.database.repositories.memory import MemoryRepository
from app.schemas.memory import MemoryFact, MemoryType

router = APIRouter()


@router.get("", response_model=list[MemoryFact])
async def get_memories(
    category: MemoryType | None = None,
    user_id: str = Depends(get_current_user_id),
):
    """The signed-in user's stored facts, optionally only one category."""
    return await MemoryRepository().get_facts(user_id, category=category, limit=100)


@router.delete("/{fact_id}")
async def delete_memory(fact_id: str, user_id: str = Depends(get_current_user_id)):
    """Delete one of the signed-in user's facts."""
    deleted = await MemoryRepository().delete_fact(fact_id, user_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Memory not found")
    return {"status": "success"}
