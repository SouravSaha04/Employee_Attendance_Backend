
from django.urls import path
from .views import FaceEnrollmentAPIView, EmployeeFaceImageAPIView
from .views import (
    EmployeeListCreateAPIView,
    EmployeeDetailAPIView,
    MyEmployeeProfileAPIView,
)

urlpatterns = [
    path("", EmployeeListCreateAPIView.as_view(), name="employee-list-create"),
    path("me/", MyEmployeeProfileAPIView.as_view(), name="employee-me"),
    path(
        "<int:employee_id>/face-image/",
        EmployeeFaceImageAPIView.as_view(),
        name="employee-face-image",
    ),
    path("<int:pk>/", EmployeeDetailAPIView.as_view(), name="employee-detail"),
    path("<int:employee_id>/face-enrollment/", FaceEnrollmentAPIView.as_view(), name="face-enrollment"),
]
