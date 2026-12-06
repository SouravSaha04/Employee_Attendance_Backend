
from django.urls import path

from .views import (
    OfficeLocationListCreateAPIView,
    OfficeLocationDetailAPIView,
)

urlpatterns = [
    path("", OfficeLocationListCreateAPIView.as_view(), name="office-list-create"),
    path("<int:pk>/", OfficeLocationDetailAPIView.as_view(), name="office-detail"),
]
