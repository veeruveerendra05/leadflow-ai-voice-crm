from typing import List, Optional, Dict, Any
from fastapi import APIRouter, HTTPException, Query, status, Depends

from schemas.schemas import LeadCreate, LeadUpdate, LeadResponse
import services.lead_service as lead_service
import services.activity_service as activity_service
from routes.auth import get_current_user

router = APIRouter(prefix="/api/leads", tags=["Leads"])


@router.get("", response_model=List[LeadResponse])
def list_leads(
    search: Optional[str] = Query(None, description="Search by name, location, requirements"),
    status: Optional[str] = Query(None, description="Filter by status: NEW, HOT, WARM, COLD, etc."),
    location: Optional[str] = Query(None, description="Filter by location"),
    property_type: Optional[str] = Query(None, description="Filter by property type"),
    limit: int = Query(100, ge=1, le=500),
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """Retrieve all leads belonging to the authenticated user with optional search and filters."""
    user_id = current_user["user_id"]
    return lead_service.get_all_leads(
        user_id=user_id,
        search=search,
        status=status,
        location=location,
        property_type=property_type,
        limit=limit
    )


@router.post("", response_model=LeadResponse, status_code=status.HTTP_201_CREATED)
def create_lead(
    lead_in: LeadCreate,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """Manually or programmatically create a new lead bound to the authenticated user."""
    user_id = current_user["user_id"]
    new_lead = lead_service.create_lead(lead_in, user_id=user_id)
    activity_service.log_activity(
        intent="CREATE_LEAD",
        action=f"Created lead {new_lead.customer_name} ({new_lead.configuration or 'Property'} in {new_lead.location or 'N/A'})",
        customer_name=new_lead.customer_name,
        lead_id=new_lead.lead_id,
        result="SUCCESS",
        user_id=user_id
    )
    return new_lead


@router.get("/{lead_id}", response_model=LeadResponse)
def get_lead(
    lead_id: str,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """Retrieve a single lead verifying user ownership."""
    user_id = current_user["user_id"]
    lead = lead_service.get_lead_by_id(lead_id, user_id=user_id)
    if not lead:
        raise HTTPException(status_code=404, detail=f"Lead with id '{lead_id}' not found or access denied")
    return lead


@router.put("/{lead_id}", response_model=LeadResponse)
def update_lead(
    lead_id: str,
    lead_update: LeadUpdate,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """Update existing lead details verifying user ownership."""
    user_id = current_user["user_id"]
    lead = lead_service.get_lead_by_id(lead_id, user_id=user_id)
    if not lead:
        raise HTTPException(status_code=404, detail=f"Lead with id '{lead_id}' not found or access denied")

    updated = lead_service.update_lead(lead_id, lead_update, user_id=user_id)
    activity_service.log_activity(
        intent="UPDATE_LEAD",
        action=f"Updated lead {lead.customer_name}",
        customer_name=lead.customer_name,
        lead_id=lead_id,
        result="SUCCESS",
        user_id=user_id
    )
    return updated


@router.delete("/{lead_id}")
def delete_lead(
    lead_id: str,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """Delete a lead verifying user ownership."""
    user_id = current_user["user_id"]
    lead = lead_service.get_lead_by_id(lead_id, user_id=user_id)
    if not lead:
        raise HTTPException(status_code=404, detail=f"Lead with id '{lead_id}' not found or access denied")

    deleted = lead_service.delete_lead(lead_id, user_id=user_id)
    if not deleted:
        raise HTTPException(status_code=500, detail="Failed to delete lead")

    activity_service.log_activity(
        intent="DELETE_LEAD",
        action=f"Deleted lead {lead.customer_name}",
        customer_name=lead.customer_name,
        lead_id=lead_id,
        result="SUCCESS",
        user_id=user_id
    )
    return {"success": True, "message": f"Lead '{lead_id}' successfully deleted"}
