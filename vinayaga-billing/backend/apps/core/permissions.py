from rest_framework.permissions import SAFE_METHODS, BasePermission

ADMIN = "admin"


class HasOrganization(BasePermission):
    message = "Your account is not linked to a company."

    def has_permission(self, request, view):
        user = request.user
        return bool(user and user.is_authenticated and user.organization_id)


class IsAdminRole(HasOrganization):
    message = "Administrator access required."

    def has_permission(self, request, view):
        return super().has_permission(request, view) and request.user.role == ADMIN


class AdminWriteOrRead(HasOrganization):
    """Any user of the company may read; only administrators may change."""

    message = "Only administrators can change this."

    def has_permission(self, request, view):
        if not super().has_permission(request, view):
            return False
        return request.method in SAFE_METHODS or request.user.role == ADMIN
