from typing import Dict, Any
from fastapi import APIRouter, Depends

from schemas.schemas import DashboardStatsResponse
import services.analytics_service as analytics_service
from routes.auth import get_current_user

router = APIRouter(prefix="/api/analytics", tags=["Analytics"])


@router.get("", response_model=DashboardStatsResponse)
def get_dashboard_stats(current_user: Dict[str, Any] = Depends(get_current_user)):
    """Returns aggregated real-time dashboard metrics strictly scoped to the authenticated user."""
    return analytics_service.get_dashboard_analytics(user_id=current_user["user_id"])
