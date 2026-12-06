import json
import math
import requests

from cryptography.fernet import InvalidToken
from cryptography.fernet import Fernet
from django.http import HttpResponse
from django.conf import settings
from django.shortcuts import get_object_or_404

from rest_framework import status
from rest_framework.exceptions import PermissionDenied
from rest_framework.parsers import MultiPartParser, FormParser
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import IsAdminRole
from .models import Employee, FaceTemplate



from django.db import transaction
from django.shortcuts import get_object_or_404

from rest_framework import generics
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated

from accounts.permissions import IsAdminRole, IsEmployeeRole
from .models import Employee
from .serializers import (
    EmployeeSerializer,
    EmployeeCreateSerializer,
    get_employee_profile_image_url,
)


class EmployeeListCreateAPIView(generics.ListCreateAPIView):
    queryset = Employee.objects.select_related(
        "user",
        "office",
        "face_template",
    ).all()
    permission_classes = [IsAuthenticated, IsAdminRole]

    def get_serializer_class(self):
        if self.request.method == "POST":
            return EmployeeCreateSerializer
        return EmployeeSerializer

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        employee = serializer.save()

        return_response = EmployeeSerializer(
            employee, context=self.get_serializer_context()
        )
        from rest_framework.response import Response
        from rest_framework import status

        return Response(
            return_response.data,
            status=status.HTTP_201_CREATED,
        )


class EmployeeDetailAPIView(generics.RetrieveUpdateAPIView):
    serializer_class = EmployeeSerializer
    permission_classes = [IsAuthenticated, IsAdminRole]
    queryset = Employee.objects.select_related(
        "user",
        "office",
        "face_template",
    ).all()

    @transaction.atomic
    def perform_update(self, serializer):
        employee = serializer.save()

        if employee.is_active != employee.user.is_active:
            employee.user.is_active = employee.is_active
            employee.user.save(update_fields=["is_active"])


class MyEmployeeProfileAPIView(generics.RetrieveAPIView):
    serializer_class = EmployeeSerializer
    permission_classes = [IsAuthenticated, IsEmployeeRole]

    def get_object(self):
        return get_object_or_404(
            Employee.objects.select_related(
                "user",
                "office",
                "face_template",
            ),
            user=self.request.user,
            is_active=True,
        )

class FaceEnrollmentAPIView(APIView):
    permission_classes = [IsAuthenticated, IsAdminRole]
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request, employee_id):
        employee = get_object_or_404(
            Employee.objects.select_related("user"),
            pk=employee_id,
            is_active=True,
            user__is_active=True,
        )

        image = request.FILES.get("image")

        if not image:
            return Response(
                {"detail": "An image file is required."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        allowed_types = {"image/jpeg", "image/png", "image/webp"}

        if image.content_type not in allowed_types:
            return Response(
                {"detail": "Upload a JPEG, PNG, or WebP image."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if image.size > 5_000_000:
            return Response(
                {"detail": "Image must not exceed 5 MB."},
                status=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            )

        if not settings.FACE_ENCRYPTION_KEY:
            return Response(
                {"detail": "Face encryption is not configured."},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        if not settings.FACE_AI_SERVICE_TOKEN:
            return Response(
                {"detail": "Face AI service credentials are not configured."},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        try:
            encryption = Fernet(
                settings.FACE_ENCRYPTION_KEY.encode()
            )
        except (ValueError, TypeError):
            return Response(
                {"detail": "Face encryption key is invalid."},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

        image_bytes = image.read()

        try:
            response = requests.post(
                f"{settings.FACE_AI_SERVICE_URL.rstrip('/')}/internal/embedding",
                headers={
                    "X-Service-Token": settings.FACE_AI_SERVICE_TOKEN,
                },
                files={
                    "image": (
                        image.name,
                        image_bytes,
                        image.content_type,
                    )
                },
                timeout=30,
            )
        except requests.RequestException:
            return Response(
                {"detail": "Face AI service is unavailable."},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        if response.status_code != 200:
            try:
                error = response.json().get(
                    "detail", "Face processing failed."
                )
            except ValueError:
                error = "Face processing failed."

            return Response(
                {"detail": error},
                status=(
                    status.HTTP_422_UNPROCESSABLE_ENTITY
                    if response.status_code == 422
                    else status.HTTP_502_BAD_GATEWAY
                ),
            )

        try:
            result = response.json()
            embedding = result["embedding"]
            model_name = result["model_name"]
            model_version = result.get("model_version", "")

            if (
                not isinstance(embedding, list)
                or len(embedding) != 512
                or not all(
                    isinstance(value, (int, float))
                    and not isinstance(value, bool)
                    and math.isfinite(value)
                    for value in embedding
                )
            ):
                raise ValueError("Invalid embedding returned by AI service.")

            if not all(
                isinstance(value, str)
                for value in (model_name, model_version)
            ):
                raise ValueError("Invalid model metadata.")

            encrypted_embedding = encryption.encrypt(
                json.dumps(embedding).encode("utf-8")
            )
            encrypted_image = encryption.encrypt(image_bytes)

        except (ValueError, KeyError, TypeError):
            return Response(
                {"detail": "AI service returned an invalid result."},
                status=status.HTTP_502_BAD_GATEWAY,
            )

        template, created = FaceTemplate.objects.update_or_create(
            employee=employee,
            defaults={
                "encrypted_embedding": encrypted_embedding,
                "encrypted_image": encrypted_image,
                "image_content_type": image.content_type,
                "model_name": model_name,
                "model_version": model_version,
            },
        )

        return Response(
            {
                "message": (
                    "Face enrolled successfully."
                    if created
                    else "Face template updated successfully."
                ),
                "employee_id": employee.employee_id,
                "template_id": template.pk,
                "profile_image": get_employee_profile_image_url(
                    employee,
                    request,
                ),
                "model_name": template.model_name,
                "model_version": template.model_version,
            },
            status=(
                status.HTTP_201_CREATED
                if created
                else status.HTTP_200_OK
            ),
        )


class EmployeeFaceImageAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, employee_id):
        employee = get_object_or_404(
            Employee.objects.select_related("user", "face_template"),
            pk=employee_id,
            is_active=True,
            user__is_active=True,
        )

        if (
            request.user.role != "ADMIN"
            and employee.user_id != request.user.pk
        ):
            raise PermissionDenied(
                "You do not have permission to view this face image."
            )

        try:
            template = employee.face_template
        except FaceTemplate.DoesNotExist:
            return Response(
                {"detail": "No face image is available."},
                status=status.HTTP_404_NOT_FOUND,
            )

        if not template.encrypted_image:
            return Response(
                {"detail": "No face image is available."},
                status=status.HTTP_404_NOT_FOUND,
            )

        try:
            image_bytes = get_face_fernet().decrypt(
                bytes(template.encrypted_image)
            )
        except (InvalidToken, ValueError):
            return Response(
                {"detail": "Stored face image could not be read."},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

        response = HttpResponse(
            image_bytes,
            content_type=template.image_content_type,
        )
        response["Cache-Control"] = "private, no-store"
        response["X-Content-Type-Options"] = "nosniff"
        return response


def get_face_fernet():
    key = settings.FACE_ENCRYPTION_KEY

    if not key:
        raise ValueError("Face encryption is not configured.")

    try:
        return Fernet(key.encode() if isinstance(key, str) else key)
    except (ValueError, TypeError) as exc:
        raise ValueError("FACE_ENCRYPTION_KEY is invalid.") from exc
