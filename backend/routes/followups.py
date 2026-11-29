from typing import List, Optional, Dict, Any
from fastapi import APIRouter, HTTPException, Query, status, Depends

from schemas.schemas import FollowupCreate, FollowupUpdate, FollowupResponse
import services.followup_service as followup_service
import services.activity_service as activity_service
from routes.auth import get_current_user

router = APIRouter(prefix="/api/followups", tags=["Followups"])


@router.get("", response_model=List[FollowupResponse])
def list_followups(
    status: Optional[str] = Query(None, description="Filter: PENDING, COMPLETED, RESCHEDULED"),
    filter_type: Optional[str] = Query(None, description="Filter: today, upcoming, overdue, completed"),
    limit: int = Query(100, ge=1, le=500),
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """List follow-ups belonging to authenticated user with support for today/upcoming/overdue filtering."""
    user_id = current_user["user_id"]
    return followup_service.get_all_followups(
        user_id=user_id,
        status=status,
        filter_type=filter_type,
        limit=limit
    )


@router.post("", response_model=FollowupResponse, status_code=status.HTTP_201_CREATED)
def create_followup(
    fup_in: FollowupCreate,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """Create a new scheduled follow-up bound to authenticated user."""
    user_id = current_user["user_id"]
    new_fup = followup_service.create_followup(fup_in, user_id=user_id)
    activity_service.log_activity(
        intent="SCHEDULE_FOLLOWUP",
        action=f"Scheduled follow-up with {new_fup.customer_name} for {new_fup.scheduled_at}",
        customer_name=new_fup.customer_name,
        lead_id=new_fup.lead_id,
        result="SUCCESS",
        user_id=user_id
    )
    return new_fup


@router.get("/{fup_id}", response_model=FollowupResponse)
def get_followup(
    fup_id: str,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """Get single follow-up details verifying user ownership."""
    user_id = current_user["user_id"]
    fup = followup_service.get_followup_by_id(fup_id, user_id=user_id)
    if not fup:
        raise HTTPException(status_code=404, detail=f"Followup with id '{fup_id}' not found or access denied")
    return fup


@router.put("/{fup_id}", response_model=FollowupResponse)
def update_followup(
    fup_id: str,
    fup_update: FollowupUpdate,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """Update follow-up time, notes, status, or priority verifying ownership."""
    user_id = current_user["user_id"]
    fup = followup_service.get_followup_by_id(fup_id, user_id=user_id)
    if not fup:
        raise HTTPException(status_code=404, detail=f"Followup with id '{fup_id}' not found or access denied")

    updated = followup_service.update_followup(fup_id, fup_update, user_id=user_id)
    activity_service.log_activity(
        intent="RESCHEDULE_FOLLOWUP",
        action=f"Updated follow-up for {fup.customer_name}",
        customer_name=fup.customer_name,
        lead_id=fup.lead_id,
        result="SUCCESS",
        user_id=user_id
    )
    return updated


@router.patch("/{fup_id}/complete", response_model=FollowupResponse)
def mark_completed(
    fup_id: str,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """Mark a follow-up task as COMPLETED verifying ownership."""
    user_id = current_user["user_id"]
    fup = followup_service.get_followup_by_id(fup_id, user_id=user_id)
    if not fup:
        raise HTTPException(status_code=404, detail=f"Followup with id '{fup_id}' not found or access denied")

    updated = followup_service.mark_followup_complete(fup_id, user_id=user_id)
    activity_service.log_activity(
        intent="UPDATE_LEAD_STATUS",
        action=f"Marked follow-up with {fup.customer_name} as COMPLETED",
        customer_name=fup.customer_name,
        lead_id=fup.lead_id,
        result="SUCCESS",
        user_id=user_id
    )
    return updated


@router.delete("/{fup_id}")
def delete_followup(
    fup_id: str,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """Delete a follow-up task verifying ownership."""
    user_id = current_user["user_id"]
    fup = followup_service.get_followup_by_id(fup_id, user_id=user_id)
    if not fup:
        raise HTTPException(status_code=404, detail=f"Followup with id '{fup_id}' not found or access denied")

    deleted = followup_service.delete_followup(fup_id, user_id=user_id)
    if not deleted:
        raise HTTPException(status_code=500, detail="Failed to delete follow-up")

    return {"success": True, "message": f"Followup '{fup_id}' successfully deleted"}
