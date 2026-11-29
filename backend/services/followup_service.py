import re
import uuid
import logging
from datetime import datetime, timezone, timedelta
from typing import List, Optional, Dict, Any
from fastapi import HTTPException, status

from database import get_followups_collection, _in_memory_followups, is_mongo_connected
from schemas.schemas import FollowupCreate, FollowupUpdate, FollowupResponse, FollowupStatus

logger = logging.getLogger("followup_service")

IST = timezone(timedelta(hours=5, minutes=30))


def _now_iso() -> str:
    return datetime.now(IST).isoformat()


def _generate_followup_id(user_id: str) -> str:
    col = get_followups_collection()
    if col is not None and is_mongo_connected():
        try:
            total_count = col.count_documents({}) + 1
            candidate = f"FUP-{200 + total_count}"
            if not col.find_one({"followup_id": candidate}):
                return candidate
        except Exception:
            pass
    user_fups = [f for f in _in_memory_followups.values()]
    count = len(user_fups) + 1
    candidate = f"FUP-{200 + count}"
    if candidate not in _in_memory_followups:
        return candidate
    return f"FUP-{uuid.uuid4().hex[:6].upper()}"


def create_followup(fup_in: FollowupCreate, user_id: str = "broker_1") -> FollowupResponse:
    now = _now_iso()
    fup_id = _generate_followup_id(user_id)

    doc: Dict[str, Any] = {
        "followup_id": fup_id,
        "user_id": user_id,
        "lead_id": fup_in.lead_id,
        "customer_name": fup_in.customer_name,
        "phone": fup_in.phone or "",
        "scheduled_at": fup_in.scheduled_at,
        "status": FollowupStatus.PENDING.value,
        "notes": fup_in.notes or "",
        "priority": fup_in.priority or "medium",
        "created_at": now,
    }

    is_persistent = False
    storage_mode = "temporary_demo_storage"

    col = get_followups_collection()
    if col is not None and is_mongo_connected():
        try:
            col.insert_one(dict(doc))
            is_persistent = True
            storage_mode = "persistent_mongodb"
        except Exception as e:
            logger.error("Database persistence write failed for followup %s: %s", fup_id, str(e))
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=f"Database write failed. Unable to persist follow-up to MongoDB: {str(e)}"
            )

    doc["storage_mode"] = storage_mode
    doc["is_persistent"] = is_persistent

    _in_memory_followups[fup_id] = doc
    return FollowupResponse(**doc)


def get_all_followups(
    user_id: str,
    status: Optional[str] = None,
    filter_type: Optional[str] = None,
    limit: int = 100
) -> List[FollowupResponse]:
    """
    Retrieves followups strictly scoped to the authenticated user.
    filter_type can be:
    - 'today': scheduled for today in IST
    - 'upcoming': scheduled in the future
    - 'overdue': scheduled in the past and still PENDING
    - 'completed': completed status
    """
    col = get_followups_collection()
    all_fups: List[Dict[str, Any]] = []

    if col is not None and is_mongo_connected():
        try:
            cursor = col.find({"user_id": user_id}).sort("scheduled_at", 1).limit(limit * 3)
            for d in cursor:
                d.pop("_id", None)
                d["storage_mode"] = "persistent_mongodb"
                d["is_persistent"] = True
                all_fups.append(d)
        except Exception:
            all_fups = [f for f in _in_memory_followups.values() if f.get("user_id") == user_id]
    else:
        all_fups = [f for f in _in_memory_followups.values() if f.get("user_id") == user_id]

    for f in all_fups:
        f.setdefault("storage_mode", "temporary_demo_storage")
        f.setdefault("is_persistent", False)

    now = datetime.now(IST)
    today_str = now.strftime("%Y-%m-%d")

    filtered: List[Dict[str, Any]] = []
    for f in all_fups:
        f_status = f.get("status", "PENDING")
        sched_raw = f.get("scheduled_at", "")

        if status and status.upper() != "ALL" and f_status != status.upper():
            continue

        if filter_type == "completed":
            if f_status == FollowupStatus.COMPLETED.value:
                filtered.append(f)
        elif filter_type == "today":
            if today_str in sched_raw and f_status == FollowupStatus.PENDING.value:
                filtered.append(f)
        elif filter_type == "overdue":
            if f_status == FollowupStatus.PENDING.value and sched_raw and sched_raw[:10] < today_str:
                filtered.append(f)
        elif filter_type == "upcoming":
            if f_status == FollowupStatus.PENDING.value and (not sched_raw or sched_raw[:10] > today_str):
                filtered.append(f)
        else:
            filtered.append(f)

    return [FollowupResponse(**d) for d in filtered[:limit]]


def get_followup_by_id(followup_id: str, user_id: str) -> Optional[FollowupResponse]:
    """Retrieves a specific follow-up verifying user ownership."""
    col = get_followups_collection()
    if col is not None and is_mongo_connected():
        try:
            doc = col.find_one({"followup_id": followup_id, "user_id": user_id})
            if doc:
                doc.pop("_id", None)
                return FollowupResponse(**doc)
        except Exception:
            pass

    fup = _in_memory_followups.get(followup_id)
    if fup and fup.get("user_id") == user_id:
        return FollowupResponse(**fup)
    return None


def update_followup(followup_id: str, fup_update: FollowupUpdate, user_id: str) -> Optional[FollowupResponse]:
    """Updates a follow-up verifying user ownership."""
    now = _now_iso()
    update_data = {k: v for k, v in fup_update.model_dump(exclude_unset=True).items() if v is not None}
    if not update_data:
        return get_followup_by_id(followup_id, user_id)

    if "status" in update_data and isinstance(update_data["status"], FollowupStatus):
        update_data["status"] = update_data["status"].value

    update_data["updated_at"] = now

    col = get_followups_collection()
    if col is not None and is_mongo_connected():
        try:
            col.update_one(
                {"followup_id": followup_id, "user_id": user_id},
                {"$set": update_data}
            )
        except Exception:
            pass

    if followup_id in _in_memory_followups and _in_memory_followups[followup_id].get("user_id") == user_id:
        _in_memory_followups[followup_id].update(update_data)

    return get_followup_by_id(followup_id, user_id)


def mark_followup_complete(followup_id: str, user_id: str) -> Optional[FollowupResponse]:
    """Marks a follow-up as COMPLETED verifying user ownership and records completion timestamp."""
    now = _now_iso()
    return update_followup(
        followup_id, 
        FollowupUpdate(status=FollowupStatus.COMPLETED, completed_at=now), 
        user_id
    )


def find_all_pending_followups_by_customer(customer_name: str, user_id: str) -> List[FollowupResponse]:
    """Finds all pending follow-ups for a customer by name, sorted chronologically."""
    clean_name = (
        customer_name.lower()
        .replace("'s", "")
        .replace("garu", "")
        .replace("gari", "")
        .replace("ji", "")
        .replace("bhai", "")
        .replace("saab", "")
        .strip()
    )
    results: List[FollowupResponse] = []
    seen_ids = set()

    col = get_followups_collection()
    if col is not None and is_mongo_connected():
        try:
            cursor = col.find({
                "user_id": user_id,
                "status": FollowupStatus.PENDING.value,
                "customer_name": {"$regex": re.escape(clean_name), "$options": "i"}
            }).sort("scheduled_at", 1)
            for doc in cursor:
                doc.pop("_id", None)
                f = FollowupResponse(**doc)
                results.append(f)
                seen_ids.add(f.followup_id)
        except Exception:
            pass

    for fup in _in_memory_followups.values():
        if fup.get("user_id") == user_id and fup.get("status") == FollowupStatus.PENDING.value:
            fup_id = fup.get("followup_id")
            if fup_id not in seen_ids:
                stored_name = (fup.get("customer_name") or "").lower()
                if clean_name in stored_name or stored_name in clean_name:
                    results.append(FollowupResponse(**fup))
                    seen_ids.add(fup_id)

    return results


def find_pending_followup_by_customer(customer_name: str, user_id: str) -> Optional[FollowupResponse]:
    """Finds the most relevant pending follow-up for a customer by name."""
    pending_list = find_all_pending_followups_by_customer(customer_name, user_id)
    return pending_list[0] if pending_list else None


def complete_followup_for_customer(customer_name: str, user_id: str) -> Optional[FollowupResponse]:
    """Finds and marks a customer's active pending follow-up as completed."""
    pending = find_pending_followup_by_customer(customer_name, user_id)
    if pending:
        return mark_followup_complete(pending.followup_id, user_id)
    return None


def delete_followup(followup_id: str, user_id: str) -> bool:
    """Deletes a follow-up verifying user ownership."""
    deleted = False
    col = get_followups_collection()
    if col is not None and is_mongo_connected():
        try:
            res = col.delete_one({"followup_id": followup_id, "user_id": user_id})
            deleted = res.deleted_count > 0
        except Exception:
            deleted = False

    if followup_id in _in_memory_followups and _in_memory_followups[followup_id].get("user_id") == user_id:
        del _in_memory_followups[followup_id]
        deleted = True

    return deleted
