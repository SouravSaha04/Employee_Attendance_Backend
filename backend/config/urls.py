from django.contrib import admin
from django.http import JsonResponse
from django.urls import include, path


def health_check(request):
    return JsonResponse(
        {
            "success": True,
            "message": "Face Attendance API is running.",
        }
    )


urlpatterns = [
    path("", health_check, name="health-check"),
    path("admin/", admin.site.urls),
    path("api/auth/", include("accounts.urls")),
    path("api/employees/", include("employees.urls")),
    path("api/offices/", include("offices.urls")),
    path("api/attendance/", include("attendance.urls")),
    path("api/reports/", include("reports.urls")),
]
