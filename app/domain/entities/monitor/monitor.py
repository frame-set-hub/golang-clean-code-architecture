from pydantic import BaseModel


class MonitorEntity(BaseModel):
    """Health check response entity."""

    name: str
    version: str
