from fastapi import APIRouter, Depends

from app.config.settings import Settings
from app.domain.entities.monitor.monitor import MonitorEntity
from app.interface.handlers.fastapi.dependencies import get_settings

router = APIRouter(tags=["Monitor"])


@router.get("/", response_model=MonitorEntity, status_code=200)
def health_check(settings: Settings = Depends(get_settings)) -> MonitorEntity:
    """Return service name and version."""
    return MonitorEntity(name=settings.APP_NAME, version=settings.APP_VERSION)
