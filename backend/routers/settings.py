from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field

from routers.auth import get_current_user_required
from services.notification_settings_store import (
    get_notification_settings,
    upsert_notification_settings,
)
from services.notifications_dispatcher import send_due_notifications

router = APIRouter(prefix="/settings", tags=["settings"])

Cadence = Literal["hourly", "daily", "weekly"]


class Location(BaseModel):
    label: str = Field(..., min_length=1, max_length=128)
    lat: float = Field(..., ge=-90, le=90)
    lon: float = Field(..., ge=-180, le=180)


class NotificationSettingsResponse(BaseModel):
    email_enabled: bool
    cadence: Cadence
    location: Location


class UpdateNotificationSettingsRequest(BaseModel):
    email_enabled: Optional[bool] = None
    cadence: Optional[Cadence] = None
    location: Optional[Location] = None


@router.get("/notifications", response_model=NotificationSettingsResponse)
async def get_my_notification_settings(user: dict = Depends(get_current_user_required)):
    row = await get_notification_settings(user["id"])
    if not row:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to load notification settings",
        )

    return NotificationSettingsResponse(
        email_enabled=bool(row.get("email_enabled", True)),
        cadence=str(row.get("cadence") or "daily"),
        location=Location(
            label=str(row.get("location_label") or ""),
            lat=float(row.get("location_lat") or 0.0),
            lon=float(row.get("location_lon") or 0.0),
        ),
    )


@router.put("/notifications", response_model=NotificationSettingsResponse)
async def update_my_notification_settings(
    req: UpdateNotificationSettingsRequest,
    user: dict = Depends(get_current_user_required),
):
    patch = {}
    if req.email_enabled is not None:
        patch["email_enabled"] = req.email_enabled
    if req.cadence is not None:
        patch["cadence"] = req.cadence
    if req.location is not None:
        patch["location_label"] = req.location.label
        patch["location_lat"] = req.location.lat
        patch["location_lon"] = req.location.lon

    try:
        row = await upsert_notification_settings(user["id"], patch)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e),
        )

    return NotificationSettingsResponse(
        email_enabled=bool(row.get("email_enabled", True)),
        cadence=str(row.get("cadence") or "daily"),
        location=Location(
            label=str(row.get("location_label") or ""),
            lat=float(row.get("location_lat") or 0.0),
            lon=float(row.get("location_lon") or 0.0),
        ),
    )