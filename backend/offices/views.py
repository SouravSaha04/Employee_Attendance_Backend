
from rest_framework import generics
from rest_framework.permissions import IsAuthenticated

from accounts.permissions import IsAdminRole
from .models import OfficeLocation
from .serializers import OfficeLocationSerializer


class OfficeLocationListCreateAPIView(generics.ListCreateAPIView):
    queryset = OfficeLocation.objects.all().order_by("-created_at")
    serializer_class = OfficeLocationSerializer
    permission_classes = [IsAuthenticated, IsAdminRole]


class OfficeLocationDetailAPIView(generics.RetrieveUpdateDestroyAPIView):
    queryset = OfficeLocation.objects.all()
    serializer_class = OfficeLocationSerializer
    permission_classes = [IsAuthenticated, IsAdminRole]
    http_method_names = ["get", "patch", "put", "delete", "head", "options"]

    def perform_destroy(self, instance):
        # Soft-delete: retain historical references.
        instance.is_active = False
        instance.save(update_fields=["is_active", "updated_at"])
