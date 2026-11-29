import uuid
from datetime import datetime, timezone, timedelta
from typing import List, Optional, Dict, Any

from database import get_activities_collection, _in_memory_activities, is_mongo_connected
from schemas.schemas import ActivityResponse

IST = timezone(timedelta(hours=5, minutes=30))


def _now_iso() -> str:
    return datetime.now(IST).isoformat()


def _generate_activity_id() -> str:
    col = get_activities_collection()
    if col is not None and is_mongo_connected():
        try:
            total_count = col.count_documents({}) + 1
            candidate = f"ACT-{300 + total_count}"
            if not col.find_one({"activity_id": candidate}):
                return candidate
        except Exception:
            pass
    count = len(_in_memory_activities) + 1
    candidate = f"ACT-{300 + count}"
    if not any(a.get("activity_id") == candidate for a in _in_memory_activities):
        return candidate
    return f"ACT-{uuid.uuid4().hex[:6].upper()}"


def log_activity(
    intent: str,
    action: str,
    customer_name: Optional[str] = None,
    lead_id: Optional[str] = None,
    result: str = "SUCCESS",
    transcript: Optional[str] = None,
    user_id: str = "broker_1"
) -> ActivityResponse:
    now = _now_iso()
    activity_id = _generate_activity_id()

    doc: Dict[str, Any] = {
        "activity_id": activity_id,
        "user_id": user_id,
        "lead_id": lead_id,
        "customer_name": customer_name,
        "intent": intent,
        "action": action,
        "result": result,
        "transcript": transcript,
        "created_at": now,
    }

    col = get_activities_collection()
    if col is not None and is_mongo_connected():
        try:
            col.insert_one(dict(doc))
        except Exception:
            pass

    _in_memory_activities.insert(0, doc)
    return ActivityResponse(**doc)


def get_activities(user_id: str, limit: int = 50) -> List[ActivityResponse]:
    """Retrieves activities strictly scoped to the authenticated user, excluding hidden/deleted entries."""
    col = get_activities_collection()
    if col is not None and is_mongo_connected():
        try:
            cursor = col.find({"user_id": user_id, "is_deleted": {"$ne": True}}).sort("created_at", -1).limit(limit)
            items = []
            for d in cursor:
                d.pop("_id", None)
                items.append(d)
            return [ActivityResponse(**i) for i in items]
        except Exception:
            pass

    user_acts = [a for a in _in_memory_activities if a.get("user_id") == user_id and not a.get("is_deleted")]
    return [ActivityResponse(**i) for i in user_acts[:limit]]


def delete_activity(activity_id: str, user_id: str) -> bool:
    """Soft-deletes or hides an activity record strictly scoped to the authenticated user."""
    found = False
    col = get_activities_collection()
    if col is not None and is_mongo_connected():
        try:
            res = col.update_one(
                {"activity_id": activity_id, "user_id": user_id},
                {"$set": {"is_deleted": True, "deleted_at": _now_iso()}}
            )
            found = res.matched_count > 0
        except Exception:
            pass

    for a in _in_memory_activities:
        if a.get("activity_id") == activity_id and a.get("user_id") == user_id:
            a["is_deleted"] = True
            found = True

    return found
