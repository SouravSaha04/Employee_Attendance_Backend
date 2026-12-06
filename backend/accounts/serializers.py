
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password

from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer

from employees.models import Employee
from employees.serializers import get_employee_profile_image_url

User = get_user_model()


class LoginTokenSerializer(TokenObtainPairSerializer):
    """
    JWT login serializer.

    Returns:
    {
        "refresh": "...",
        "access": "...",
        "user": {
            "id": 1,
            "username": "...",
            "email": "...",
            "first_name": "...",
            "last_name": "...",
            "role": "ADMIN"
        }
    }
    """

    @classmethod
    def get_token(cls, user):
        token = super().get_token(user)

        # Include the user's application role in the JWT claims.
        token["role"] = user.role

        return token

    def validate(self, attrs):
        data = super().validate(attrs)

        user = self.user

        data["user"] = {
            "id": user.id,
            "username": user.username,
            "email": user.email,
            "first_name": user.first_name,
            "last_name": user.last_name,
            "role": user.role,
            "profile_image": self.get_profile_image(user),
        }

        return data

    def get_profile_image(self, user):
        try:
            employee = user.employee_profile
        except Employee.DoesNotExist:
            return None

        return get_employee_profile_image_url(
            employee,
            self.context.get("request"),
        )


class CurrentUserProfileSerializer(serializers.ModelSerializer):
    """
    Retrieve and update the authenticated user's profile.
    Users cannot change their own username or application role here.
    """

    profile_image = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            "id",
            "username",
            "first_name",
            "last_name",
            "email",
            "role",
            "profile_image",
        ]
        read_only_fields = [
            "id",
            "username",
            "role",
        ]

    def get_profile_image(self, user):
        try:
            employee = user.employee_profile
        except Employee.DoesNotExist:
            return None

        return get_employee_profile_image_url(
            employee,
            self.context.get("request"),
        )

    def validate_email(self, value):
        value = value.strip()

        if not value:
            raise serializers.ValidationError(
                "Email address cannot be empty."
            )

        existing_user = User.objects.filter(
            email__iexact=value
        ).exclude(
            pk=self.instance.pk
        )

        if existing_user.exists():
            raise serializers.ValidationError(
                "This email address is already in use."
            )

        return value


class ChangePasswordSerializer(serializers.Serializer):
    """
    Validate the current password and the requested new password.
    The view must save the new password using user.set_password().
    """

    current_password = serializers.CharField(
        write_only=True,
        trim_whitespace=False,
    )

    new_password = serializers.CharField(
        write_only=True,
        trim_whitespace=False,
    )

    def validate(self, attrs):
        user = self.context["request"].user
        current_password = attrs["current_password"]
        new_password = attrs["new_password"]

        if not user.check_password(current_password):
            raise serializers.ValidationError({
                "current_password": "Your current password is incorrect."
            })

        if current_password == new_password:
            raise serializers.ValidationError({
                "new_password": (
                    "Choose a password different from your current password."
                )
            })

        validate_password(new_password, user=user)

        return attrs
