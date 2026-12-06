
from django.urls import path
from rest_framework_simplejwt.views import TokenRefreshView

from .views import (
    LoginView,
    CurrentUserProfileAPIView,
    ChangePasswordAPIView,
)

urlpatterns = [
    # Authentication
    path("login/", LoginView.as_view(), name="login"),
    path(
        "token/refresh/",
        TokenRefreshView.as_view(),
        name="token-refresh",
    ),

    # Current authenticated user
    path(
        "me/",
        CurrentUserProfileAPIView.as_view(),
        name="current-user-profile",
    ),

    # Password management
    path(
        "change-password/",
        ChangePasswordAPIView.as_view(),
        name="change-password",
    ),
]
