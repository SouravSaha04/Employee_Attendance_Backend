
from rest_framework import serializers

from employees.serializers import get_employee_profile_image_url
from .models import AttendanceRecord


class AttendanceRecordSerializer(serializers.ModelSerializer):
    employee_id = serializers.CharField(
        source="employee.employee_id",
        read_only=True,
    )
    employee_name = serializers.SerializerMethodField()
    employee_profile_image = serializers.SerializerMethodField()
    office_name = serializers.CharField(
        source="office.name",
        read_only=True,
    )

    class Meta:
        model = AttendanceRecord
        fields = [
            "id",
            "employee_id",
            "employee_name",
            "employee_profile_image",
            "office",
            "office_name",
            "work_date",
            "check_in",
            "check_out",
            "status",
            "location_verified",
            "face_verified",
            "liveness_verified",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields

    def get_employee_name(self, obj):
        return obj.employee.user.get_full_name()

    def get_employee_profile_image(self, obj):
        return get_employee_profile_image_url(
            obj.employee,
            self.context.get("request"),
        )
