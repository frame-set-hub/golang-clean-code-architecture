from app.domain.entities.crud.models import ICRUDDataModel
from app.domain.models.user import UserModel, UserPermissionModel, UserTokenModel

CRUD_MODELS: list[type[ICRUDDataModel]] = [
    # PostgreSQL
    UserModel,
    UserTokenModel,
    UserPermissionModel,
    # MongoDB (add Mongo models here)
]
