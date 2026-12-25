
from fastapi import APIRouter, Depends, HTTPException, status

from app.core.dependencies import require_admin
from app.models.user import User
from app.services.simulator import simulate_and_broadcast


router = APIRouter()


@router.post(
    "/matches/{match_id}/simulate",
    status_code=status.HTTP_200_OK,
)
async def simulate_delivery(
    match_id: str,
    current_user: User = Depends(require_admin),
):
    """
    Allow administrators to trigger one simulated delivery.

    The existing simulator service handles persistence,
    scoring, locking and WebSocket broadcasting.
    """

    result = await simulate_and_broadcast(match_id)

    if result is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "Unable to simulate delivery. "
                "Check that the match and its current innings exist."
            ),
        )

    if result.get("event") == "match_completed":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This match has already been completed.",
        )

    return {
        "message": (
            "Delivery simulated successfully."
            if result.get("event") == "ball"
            else "Innings transition processed."
        ),
        "triggered_by": current_user.id,
        **result,
    }
