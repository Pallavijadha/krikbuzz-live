
from fastapi import APIRouter, Depends

from app.core.dependencies import get_current_user, require_admin
from app.models.user import User

router = APIRouter()


@router.get("/protected")
def protected_route(current_user: User = Depends(get_current_user)):
    return {
        "message": "Authentication successful",
        "user_id": current_user.id,
        "email": current_user.email,
        "role": current_user.role,
    }


@router.get("/admin-only")
def admin_route(current_user: User = Depends(require_admin)):
    return {
        "message": "Admin access granted",
        "user_id": current_user.id,
        "role": current_user.role,
    }
