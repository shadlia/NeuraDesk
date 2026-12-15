from fastapi import APIRouter, Depends, HTTPException

from app.api.deps import get_current_user_id
from app.schemas.proof_of_work import ProofOfWorkDraft, ProofOfWorkRequest
from app.services.proof_of_work_service import ProofOfWorkGenerationError, ProofOfWorkService

router = APIRouter()


def get_proof_of_work_service() -> ProofOfWorkService:
    return ProofOfWorkService()


@router.post("/generate", response_model=ProofOfWorkDraft)
async def generate_proof_of_work(
    req: ProofOfWorkRequest,
    user_id: str = Depends(get_current_user_id),
    service: ProofOfWorkService = Depends(get_proof_of_work_service),
):
    """
    Draft a weekly recap, review notes, CV bullets or a LinkedIn post from the
    signed-in user's stored memories in the given time range.
    """
    try:
        return await service.generate(
            user_id=user_id,
            output_format=req.format,
            start_date=req.start_date,
            end_date=req.end_date,
        )
    except ProofOfWorkGenerationError as e:
        raise HTTPException(status_code=502, detail=str(e)) from e
