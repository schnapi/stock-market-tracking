from typing import Any

from sqladmin.authorization import Action, AuthorizationBackend
from starlette.requests import Request


class SuperuserAuthorizationBackend(AuthorizationBackend):
    def has_permission(
        self,
        request: Request,
        identity: str,
        action: str,
        obj: Any | None = None,
    ) -> bool:
        del identity, obj
        if not request.session.get("is_superuser"):
            return False
        return action in {
            Action.LIST,
            Action.DETAILS,
            Action.CREATE,
            Action.EDIT,
        }
