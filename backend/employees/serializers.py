
from django.contrib.auth import get_user_model
from django.db import transaction
from rest_framework.reverse import reverse
from rest_framework import serializers
from offices.models import OfficeLocation
from .models import Employee, FaceTemplate

User = get_user_model()


def get_employee_profile_image_url(employee, request):
    try:
        template = employee.face_template
    except FaceTemplate.DoesNotExist:
        return None

    if not template.encrypted_image:
        return None

    return reverse(
        "employee-face-image",
        kwargs={"employee_id": employee.pk},
        request=request,
    )


class EmployeeSerializer(serializers.ModelSerializer):
    username = serializers.CharField(source="user.username", read_only=True)
    email = serializers.EmailField(source="user.email", read_only=True)
    first_name = serializers.CharField(
        source="user.first_name", read_only=True
    )
    last_name = serializers.CharField(
        source="user.last_name", read_only=True
    )
    profile_image = serializers.SerializerMethodField()

    class Meta:
        model = Employee
        fields = [
            "id",
            "employee_id",
            "username",
            "email",
            "first_name",
            "last_name",
            "profile_image",
            "department",
            "phone",
            "office",
            "is_active",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "created_at",
            "updated_at",
        ]

    def get_profile_image(self, obj):
        return get_employee_profile_image_url(
            obj,
            self.context.get("request"),
        )


class EmployeeCreateSerializer(serializers.Serializer):
    username = serializers.CharField(max_length=150)
    email = serializers.EmailField()
    password = serializers.CharField(
        write_only=True, trim_whitespace=False
    )
    first_name = serializers.CharField(max_length=150)
    last_name = serializers.CharField(max_length=150)
    employee_id = serializers.CharField(max_length=30)
    department = serializers.CharField(
        max_length=100, required=False, allow_blank=True
    )
    phone = serializers.CharField(
        max_length=20, required=False, allow_blank=True
    )
    office = serializers.PrimaryKeyRelatedField(
    queryset=OfficeLocation.objects.filter(is_active=True),
    required=False,
    allow_null=True,
)

    def validate_username(self, value):
        if User.objects.filter(username=value).exists():
            raise serializers.ValidationError(
                "This username is already registered."
            )
        return value

    def validate_email(self, value):
        if User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError(
                "This email is already registered."
            )
        return value

    def validate_employee_id(self, value):
        if Employee.objects.filter(employee_id=value).exists():
            raise serializers.ValidationError(
                "This employee ID is already registered."
            )
        return value

    @transaction.atomic
    def create(self, validated_data):
        office = validated_data.pop("office", None)

        user = User.objects.create_user(
            username=validated_data.pop("username"),
            email=validated_data.pop("email"),
            password=validated_data.pop("password"),
            first_name=validated_data.pop("first_name"),
            last_name=validated_data.pop("last_name"),
            role=User.Role.EMPLOYEE,
        )

        employee = Employee.objects.create(
            user=user,
            office=office,
            **validated_data,
        )

        return employee
