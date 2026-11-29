from typing import List, Dict, Any
from fastapi import APIRouter, Query, Depends, HTTPException, status

from schemas.schemas import ActivityResponse
import services.activity_service as activity_service
from routes.auth import get_current_user

router = APIRouter(prefix="/api/activities", tags=["Activities"])


@router.get("", response_model=List[ActivityResponse])
def get_activities(
    limit: int = Query(50, ge=1, le=200),
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """Get audit trail of CRM operations and voice commands scoped to authenticated user."""
    return activity_service.get_activities(user_id=current_user["user_id"], limit=limit)


@router.delete("/{activity_id}")
def delete_activity(
    activity_id: str,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """Soft-deletes or hides an activity record strictly scoped to the authenticated user."""
    user_id = current_user["user_id"]
    success = activity_service.delete_activity(activity_id, user_id=user_id)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Activity record not found or not owned by user."
        )
    return {
        "success": True,
        "message": f"Activity {activity_id} removed from history.",
        "activity_id": activity_id
    }
