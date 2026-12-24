from sqladmin import ModelView

from app.modules.items.models import Item
from app.modules.users.models import User


class UserAdmin(ModelView, model=User):
    name = "User"
    name_plural = "Users"
    column_list = [
        "id",
        "email",
        "full_name",
        "is_active",
        "is_superuser",
        "is_verified",
        "created_at",
    ]
    column_searchable_list = ["email", "full_name"]
    column_sortable_list = [
        "email",
        "full_name",
        "is_active",
        "is_superuser",
        "created_at",
    ]
    form_columns = [
        "email",
        "full_name",
        "is_active",
        "is_superuser",
        "is_verified",
    ]
    can_create = False
    can_delete = False
    can_export = False


class ItemAdmin(ModelView, model=Item):
    name = "Item"
    name_plural = "Items"
    column_list = [
        "id",
        "title",
        "description",
        "owner_id",
        "created_at",
    ]
    column_searchable_list = ["title", "description"]
    column_sortable_list = ["title", "created_at"]
    form_columns = ["title", "description", "owner_id"]
    can_create = False
    can_delete = True
    can_export = False
