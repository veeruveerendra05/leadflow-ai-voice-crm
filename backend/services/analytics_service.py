from typing import Dict, Any, List
from database import is_mongo_connected, MONGODB_DB_NAME
from schemas.schemas import DashboardStatsResponse, LeadStatus, FollowupStatus
from services.lead_service import get_all_leads
from services.followup_service import get_all_followups


def get_dashboard_analytics(user_id: str) -> DashboardStatsResponse:
    """Calculates live dashboard metrics strictly scoped to the authenticated user."""
    leads = get_all_leads(user_id=user_id, limit=500)
    followups = get_all_followups(user_id=user_id, limit=500)

    total_leads = len(leads)
    new_leads = sum(1 for l in leads if l.status == LeadStatus.NEW)
    hot_leads = sum(1 for l in leads if l.status == LeadStatus.HOT)

    total_followups = len(followups)
    upcoming_followups = sum(1 for f in followups if f.status == FollowupStatus.PENDING)
    pending_followups = upcoming_followups
    completed_followups = sum(1 for f in followups if f.status == FollowupStatus.COMPLETED)

    # Lead distribution
    status_distribution: Dict[str, int] = {
        "NEW": 0,
        "CONTACTED": 0,
        "HOT": 0,
        "WARM": 0,
        "COLD": 0,
        "CLOSED_WON": 0,
        "CLOSED_LOST": 0,
    }
    for l in leads:
        status_key = l.status.value if hasattr(l.status, "value") else str(l.status)
        if status_key in status_distribution:
            status_distribution[status_key] += 1
        else:
            status_distribution[status_key] = 1

    # Recent 5 leads
    recent_leads = leads[:5]

    # Today's tasks (followups) - genuine date matching only, zero fake fallback
    today_tasks = get_all_followups(user_id=user_id, filter_type="today", limit=10)

    connected = is_mongo_connected()
    storage_type = "MongoDB Atlas (leadflow_db)" if connected else "Temporary In-Memory Storage"

    return DashboardStatsResponse(
        total_leads=total_leads,
        new_leads=new_leads,
        hot_leads=hot_leads,
        total_followups=total_followups,
        upcoming_followups=upcoming_followups,
        pending_followups=pending_followups,
        completed_followups=completed_followups,
        lead_status_distribution=status_distribution,
        recent_leads=recent_leads,
        today_tasks=today_tasks,
        database_connected=connected,
        storage_type=storage_type,
        is_persistent=connected,
    )
