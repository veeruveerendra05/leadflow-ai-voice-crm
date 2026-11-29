import uuid
import logging
from datetime import datetime, timezone, timedelta
from typing import List, Optional, Dict, Any
from fastapi import HTTPException, status

from database import get_leads_collection, _in_memory_leads, is_mongo_connected
from schemas.schemas import LeadCreate, LeadUpdate, LeadResponse, LeadStatus
from services.gemini_service import format_budget_inr

logger = logging.getLogger("lead_service")

# IST timezone
IST = timezone(timedelta(hours=5, minutes=30))


def _now_iso() -> str:
    return datetime.now(IST).isoformat()


def _generate_lead_id(user_id: str) -> str:
    col = get_leads_collection()
    if col is not None and is_mongo_connected():
        try:
            total_count = col.count_documents({}) + 1
            candidate = f"LEAD-{100 + total_count}"
            if not col.find_one({"lead_id": candidate}):
                return candidate
        except Exception:
            pass
    user_leads = [l for l in _in_memory_leads.values()]
    count = len(user_leads) + 1
    candidate = f"LEAD-{100 + count}"
    if candidate not in _in_memory_leads:
        return candidate
    return f"LEAD-{uuid.uuid4().hex[:6].upper()}"


def create_lead(lead_in: LeadCreate, user_id: str = "broker_1") -> LeadResponse:
    now = _now_iso()
    lead_id = _generate_lead_id(user_id)

    # Format budget if needed
    budget_formatted = lead_in.budget_formatted
    if not budget_formatted and lead_in.budget_inr:
        budget_formatted = format_budget_inr(lead_in.budget_inr)

    lead_doc: Dict[str, Any] = {
        "lead_id": lead_id,
        "user_id": user_id,
        "customer_name": lead_in.customer_name,
        "phone": lead_in.phone or "",
        "property_type": lead_in.property_type or "Apartment",
        "configuration": lead_in.configuration or "3 BHK",
        "location": lead_in.location or "Hyderabad",
        "budget_inr": lead_in.budget_inr or 0.0,
        "budget_formatted": budget_formatted or "Not specified",
        "requirements": lead_in.requirements or "",
        "status": lead_in.status.value if isinstance(lead_in.status, LeadStatus) else lead_in.status,
        "source": lead_in.source or "Voice Assistant",
        "language": lead_in.language or "English",
        "created_at": now,
        "updated_at": now,
    }

    is_persistent = False
    storage_mode = "temporary_demo_storage"

    # Save to MongoDB Atlas / Container if connection is active
    col = get_leads_collection()
    if col is not None and is_mongo_connected():
        try:
            col.insert_one(dict(lead_doc))
            is_persistent = True
            storage_mode = "persistent_mongodb"
        except Exception as e:
            logger.error("Database persistence write failed for lead %s: %s", lead_id, str(e))
            # Prevent silent redirection to temporary storage when database is configured
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=f"Database write failed. Unable to persist lead to MongoDB: {str(e)}"
            )

    lead_doc["storage_mode"] = storage_mode
    lead_doc["is_persistent"] = is_persistent

    # Keep in-memory cache synchronized per user
    _in_memory_leads[lead_id] = lead_doc
    return LeadResponse(**lead_doc)


def get_all_leads(
    user_id: str,
    search: Optional[str] = None,
    status: Optional[str] = None,
    location: Optional[str] = None,
    property_type: Optional[str] = None,
    limit: int = 100
) -> List[LeadResponse]:
    """Retrieves leads strictly scoped to the authenticated user."""
    col = get_leads_collection()
    leads_list: List[Dict[str, Any]] = []

    if col is not None and is_mongo_connected():
        try:
            query: Dict[str, Any] = {"user_id": user_id}
            if status and status.upper() != "ALL":
                query["status"] = status.upper()
            if location:
                query["location"] = {"$regex": location, "$options": "i"}
            if property_type and property_type.upper() != "ALL":
                query["property_type"] = {"$regex": property_type, "$options": "i"}
            if search:
                query["$and"] = [
                    {"user_id": user_id},
                    {"$or": [
                        {"customer_name": {"$regex": search, "$options": "i"}},
                        {"location": {"$regex": search, "$options": "i"}},
                        {"configuration": {"$regex": search, "$options": "i"}},
                        {"requirements": {"$regex": search, "$options": "i"}},
                        {"phone": {"$regex": search, "$options": "i"}},
                    ]}
                ]

            cursor = col.find(query).sort("created_at", -1).limit(limit)
            for doc in cursor:
                doc.pop("_id", None)
                doc["storage_mode"] = "persistent_mongodb"
                doc["is_persistent"] = True
                leads_list.append(doc)
            return [LeadResponse(**d) for d in leads_list]
        except Exception:
            pass

    # In-memory fallback scoped to user_id
    results = [l for l in _in_memory_leads.values() if l.get("user_id") == user_id]
    for r in results:
        r.setdefault("storage_mode", "temporary_demo_storage")
        r.setdefault("is_persistent", False)
    if status and status.upper() != "ALL":
        results = [l for l in results if l.get("status") == status.upper()]
    if location:
        results = [l for l in results if location.lower() in (l.get("location") or "").lower()]
    if property_type and property_type.upper() != "ALL":
        results = [l for l in results if property_type.lower() in (l.get("property_type") or "").lower()]
    if search:
        s_lower = search.lower()
        results = [
            l for l in results
            if s_lower in (l.get("customer_name") or "").lower()
            or s_lower in (l.get("location") or "").lower()
            or s_lower in (l.get("configuration") or "").lower()
            or s_lower in (l.get("requirements") or "").lower()
            or s_lower in (l.get("phone") or "").lower()
        ]

    results.sort(key=lambda x: x.get("created_at", ""), reverse=True)
    return [LeadResponse(**d) for d in results[:limit]]


def get_lead_by_id(lead_id: str, user_id: str) -> Optional[LeadResponse]:
    """Retrieves a specific lead enforcing ownership."""
    col = get_leads_collection()
    if col is not None and is_mongo_connected():
        try:
            doc = col.find_one({"lead_id": lead_id, "user_id": user_id})
            if doc:
                doc.pop("_id", None)
                return LeadResponse(**doc)
        except Exception:
            pass

    lead = _in_memory_leads.get(lead_id)
    if lead and lead.get("user_id") == user_id:
        return LeadResponse(**lead)
    return None

# Alias for backward compatibility
get_lead = get_lead_by_id


def find_lead_by_name(customer_name: str, user_id: str) -> Optional[LeadResponse]:
    """Finds existing lead by fuzzy or partial customer name matching for authenticated user."""
    name_clean = customer_name.lower().replace("garu", "").replace("ji", "").strip()
    col = get_leads_collection()
    if col is not None and is_mongo_connected():
        try:
            doc = col.find_one({
                "user_id": user_id,
                "customer_name": {"$regex": name_clean, "$options": "i"}
            })
            if doc:
                doc.pop("_id", None)
                return LeadResponse(**doc)
        except Exception:
            pass

    for lead in _in_memory_leads.values():
        if lead.get("user_id") == user_id:
            stored_name = (lead.get("customer_name") or "").lower()
            if name_clean in stored_name or stored_name in name_clean:
                return LeadResponse(**lead)
    return None


def update_lead(lead_id: str, update_in: LeadUpdate, user_id: str) -> Optional[LeadResponse]:
    """Updates lead attributes with user ownership verification."""
    now = _now_iso()
    update_data = {k: v for k, v in update_in.model_dump(exclude_unset=True).items() if v is not None}
    if not update_data:
        return get_lead_by_id(lead_id, user_id)

    # Convert status enum to string if present
    if "status" in update_data and isinstance(update_data["status"], LeadStatus):
        update_data["status"] = update_data["status"].value
    if "budget_inr" in update_data and update_data["budget_inr"]:
        update_data["budget_formatted"] = format_budget_inr(update_data["budget_inr"])

    update_data["updated_at"] = now

    col = get_leads_collection()
    if col is not None and is_mongo_connected():
        try:
            col.update_one(
                {"lead_id": lead_id, "user_id": user_id},
                {"$set": update_data}
            )
        except Exception:
            pass

    # Update in-memory
    if lead_id in _in_memory_leads and _in_memory_leads[lead_id].get("user_id") == user_id:
        _in_memory_leads[lead_id].update(update_data)

    return get_lead_by_id(lead_id, user_id)


def append_lead_note(lead_id: str, note: str, user_id: str) -> Optional[LeadResponse]:
    """Appends a timestamped note to an existing lead's requirements/notes."""
    lead = get_lead_by_id(lead_id, user_id)
    if not lead:
        return None
    now_str = datetime.now(IST).strftime("%d %b %Y, %I:%M %p")
    new_entry = f"[{now_str}] {note.strip()}"
    existing_req = lead.requirements or ""
    updated_req = f"{existing_req}\n{new_entry}".strip() if existing_req else new_entry
    return update_lead(lead_id, LeadUpdate(requirements=updated_req), user_id)


def delete_lead(lead_id: str, user_id: str) -> bool:
    """Deletes lead enforcing user ownership."""
    deleted = False
    col = get_leads_collection()
    if col is not None and is_mongo_connected():
        try:
            res = col.delete_one({"lead_id": lead_id, "user_id": user_id})
            deleted = res.deleted_count > 0
        except Exception:
            deleted = False

    if lead_id in _in_memory_leads and _in_memory_leads[lead_id].get("user_id") == user_id:
        del _in_memory_leads[lead_id]
        deleted = True

    return deleted
