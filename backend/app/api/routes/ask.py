
import logging

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.core.dependencies import get_current_user
from app.schemas.ask import AskMatchRequest, AskMatchResponse
from app.services.ask_match import ask_match_question

logger = logging.getLogger(__name__)

router = APIRouter()


@router.post(
    "/{match_id}/ask",
    response_model=AskMatchResponse,
    status_code=status.HTTP_200_OK,
)
def ask_match(
    match_id: str,
    request: AskMatchRequest,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    try:
        answer = ask_match_question(
            db=db,
            match_id=match_id,
            question=request.question,
        )

        return AskMatchResponse(answer=answer)

    except RuntimeError as exc:
        logger.error("Ask Match service error: %s", exc)

        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        )
