from django.urls import path

from .views import (
    AdminDashboardAPIView,
    AttendanceReportAPIView,
    AttendanceCSVExportAPIView,
)


urlpatterns = [
    path(
        "dashboard/",
        AdminDashboardAPIView.as_view(),
        name="attendance-dashboard",
    ),

    path(
        "attendance/",
        AttendanceReportAPIView.as_view(),
        name="attendance-report",
    ),

    path(
        "attendance/export/",
        AttendanceCSVExportAPIView.as_view(),
        name="attendance-export",
    ),
]