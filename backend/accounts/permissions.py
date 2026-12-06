
from rest_framework.permissions import BasePermission


class IsAdminRole(BasePermission):
    """
    Allow users with the application's ADMIN role.
    """

    message = "Admin access is required."

    def has_permission(self, request, view):
        return (
            request.user
            and request.user.is_authenticated
            and request.user.role == "ADMIN"
        )


class IsEmployeeRole(BasePermission):
    """
    Allow active employee accounts.
    """

    message = "Employee access is required."

    def has_permission(self, request, view):
        return (
            request.user
            and request.user.is_authenticated
            and request.user.role == "EMPLOYEE"
            and request.user.is_active
        )
