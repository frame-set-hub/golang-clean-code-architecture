from typing import Any

from app.domain.models.user import UserModel, UserPermissionModel, UserTokenModel

CRUD_MODELS: list[type[Any]] = [
    # PostgreSQL
    UserModel,
    UserTokenModel,
    UserPermissionModel,
    # MongoDB (add Mongo models here)
]
