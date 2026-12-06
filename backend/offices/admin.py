
from django.contrib import admin
from .models import OfficeLocation


@admin.register(OfficeLocation)
class OfficeLocationAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "name",
        "latitude",
        "longitude",
        "allowed_radius_meters",
        "is_active",
    )
    list_filter = ("is_active",)
    search_fields = ("name", "address")
