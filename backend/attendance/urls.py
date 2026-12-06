
from django.urls import path

from .views import (
    AttendanceCheckInAPIView,
    AttendanceCheckOutAPIView,
    MyAttendanceAPIView,
)

urlpatterns = [
    path(
        "check-in/",
        AttendanceCheckInAPIView.as_view(),
        name="attendance-check-in",
    ),
    path(
        "check-out/",
        AttendanceCheckOutAPIView.as_view(),
        name="attendance-check-out",
    ),
    path(
        "my-records/",
        MyAttendanceAPIView.as_view(),
        name="my-attendance",
    ),
]
