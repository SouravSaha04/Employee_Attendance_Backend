from .models import AttendanceRecord
import json
import math
import requests

from django.utils import timezone
from rest_framework import status, generics
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework import generics
from .serializers import AttendanceRecordSerializer
from accounts.permissions import IsEmployeeRole, IsAdminRole
from employees.models import Employee
from .models import AttendanceRecord

from cryptography.fernet import Fernet, InvalidToken
from django.conf import settings
from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone

from rest_framework import status
from rest_framework.parsers import MultiPartParser, FormParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import IsEmployeeRole
from employees.models import Employee, FaceTemplate


def distance_meters(lat1, lon1, lat2, lon2):
    """Calculate approximate great-circle distance using Haversine."""
    earth_radius = 6_371_000

    lat1, lon1, lat2, lon2 = map(
        math.radians, [lat1, lon1, lat2, lon2]
    )

    dlat = lat2 - lat1
    dlon = lon2 - lon1

    a = (
        math.sin(dlat / 2) ** 2
        + math.cos(lat1) * math.cos(lat2)
        * math.sin(dlon / 2) ** 2
    )

    return earth_radius * 2 * math.atan2(
        math.sqrt(a), math.sqrt(1 - a)
    )


class AttendanceCheckInAPIView(APIView):
    permission_classes = [IsAuthenticated, IsEmployeeRole]
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request):
        employee = get_object_or_404(
            Employee.objects.select_related("user", "office"),
            user=request.user,
            is_active=True,
            user__is_active=True,
        )

        office = employee.office

        if office is None or not office.is_active:
            return Response(
                {"detail": "No active office is assigned to you."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        image = request.FILES.get("image")
        if not image:
            return Response(
                {"detail": "A face image is required."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if image.content_type not in {
            "image/jpeg", "image/png", "image/webp"
        }:
            return Response(
                {"detail": "Upload a JPEG, PNG, or WebP image."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if image.size > 5_000_000:
            return Response(
                {"detail": "Image must not exceed 5 MB."},
                status=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            )

        try:
            latitude = float(request.data.get("latitude"))
            longitude = float(request.data.get("longitude"))
            accuracy = float(request.data.get("accuracy"))
        except (TypeError, ValueError):
            return Response(
                {"detail": "Valid latitude, longitude, and accuracy are required."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if not all(map(math.isfinite, [latitude, longitude, accuracy])):
            return Response(
                {"detail": "Coordinates and accuracy must be finite numbers."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
            return Response(
                {"detail": "Coordinates are out of range."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if not (0 <= accuracy <= 100):
            return Response(
                {"detail": "Location accuracy must be between 0 and 100 meters."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        distance = distance_meters(
            latitude,
            longitude,
            float(office.latitude),
            float(office.longitude),
        )

        if distance > office.allowed_radius_meters:
            return Response(
                {
                    "detail": "You are outside the permitted office area.",
                    "distance_meters": round(distance, 2),
                },
                status=status.HTTP_403_FORBIDDEN,
            )

        if not settings.FACE_ENCRYPTION_KEY or not settings.FACE_AI_SERVICE_TOKEN:
            return Response(
                {"detail": "Face verification is not configured."},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        try:
            template = FaceTemplate.objects.get(employee=employee)
        except FaceTemplate.DoesNotExist:
            return Response(
                {"detail": "Please complete face enrollment first."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            encryption = Fernet(
                settings.FACE_ENCRYPTION_KEY.encode()
            )
            stored_embedding = json.loads(
                encryption.decrypt(
                    bytes(template.encrypted_embedding)
                ).decode("utf-8")
            )
        except (InvalidToken, ValueError, TypeError, json.JSONDecodeError):
            return Response(
                {"detail": "Stored face template could not be read."},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

        try:
            ai_response = requests.post(
                f"{settings.FACE_AI_SERVICE_URL.rstrip('/')}/internal/embedding",
                headers={
                    "X-Service-Token": settings.FACE_AI_SERVICE_TOKEN
                },
                files={
                    "image": (
                        image.name,
                        image,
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

        if ai_response.status_code != 200:
            return Response(
                {"detail": "Face detection or embedding generation failed."},
                status=status.HTTP_422_UNPROCESSABLE_ENTITY,
            )

        try:
            result = ai_response.json()
            live_embedding = result["embedding"]

            if result["model_name"] != template.model_name:
                raise ValueError("Recognition model mismatch.")

            if len(live_embedding) != len(stored_embedding) or len(live_embedding) != 512:
                raise ValueError("Embedding dimensions do not match.")

            if not all(
                isinstance(v, (int, float))
                and not isinstance(v, bool)
                and math.isfinite(v)
                for v in live_embedding + stored_embedding
            ):
                raise ValueError("Invalid embedding values.")

            dot = sum(
                a * b for a, b in zip(live_embedding, stored_embedding)
            )
            norm_a = math.sqrt(sum(a * a for a in live_embedding))
            norm_b = math.sqrt(sum(b * b for b in stored_embedding))

            if norm_a == 0 or norm_b == 0:
                raise ValueError("Invalid face embedding.")

            similarity = dot / (norm_a * norm_b)

        except (ValueError, KeyError, TypeError):
            return Response(
                {"detail": "Face verification could not be completed."},
                status=status.HTTP_422_UNPROCESSABLE_ENTITY,
            )

        if similarity < settings.FACE_MATCH_THRESHOLD:
            return Response(
                {
                    "detail": "Face does not match the enrolled employee.",
                    "verified": False,
                },
                status=status.HTTP_403_FORBIDDEN,
            )

        # Liveness detection is not implemented by this endpoint.
        # This is a development prototype, not production-ready attendance.

        now = timezone.now()
        work_date = timezone.localdate(now)

        try:
            with transaction.atomic():
                record, created = AttendanceRecord.objects.get_or_create(
    employee=employee,
    work_date=work_date,
    defaults={
        "office": office,
        "check_in": now,
        "check_in_latitude": latitude,
        "check_in_longitude": longitude,
        "location_verified": True,
        "face_verified": True,
        "liveness_verified": False,
    },
)
        except IntegrityError:
            created = False
            record = None

        if not created:
            return Response(
                {"detail": "An attendance record already exists for today."},
                status=status.HTTP_409_CONFLICT,
            )

        return Response(
            {
                "message": "Check-in recorded.",
                "attendance_id": record.pk,
                "check_in": record.check_in,
                "work_date": record.work_date,
                "distance_meters": round(distance, 2),
                "face_similarity": round(similarity, 4),
                "location_verified": True,
                "face_verified": True,
                "liveness_verified": False,
            },
            status=status.HTTP_201_CREATED,
        )



# class AttendanceCheckOutAPIView(APIView):
#     permission_classes = [IsAuthenticated, IsEmployeeRole]

#     def post(self, request):
#         try:
#             employee = Employee.objects.get(
#                 user=request.user,
#                 is_active=True,
#                 user__is_active=True,
#             )
#         except Employee.DoesNotExist:
#             return Response(
#                 {"detail": "Active employee profile not found."},
#                 status=status.HTTP_404_NOT_FOUND,
#             )

#         today = timezone.localdate()

#         record = (
#             AttendanceRecord.objects
#             .filter(
#                 employee=employee,
#                 work_date=today,
#                 check_out__isnull=True,
#             )
#             .order_by("-check_in")
#             .first()
#         )

#         if record is None:
#             return Response(
#                 {
#                     "detail": (
#                         "No open attendance record found for today."
#                     )
#                 },
#                 status=status.HTTP_400_BAD_REQUEST,
#             )

#         if record.check_in is None:
#             return Response(
#                 {"detail": "The attendance record has no check-in time."},
#                 status=status.HTTP_400_BAD_REQUEST,
#             )

#         now = timezone.now()

#         if now < record.check_in:
#             return Response(
#                 {"detail": "Check-out cannot precede check-in."},
#                 status=status.HTTP_400_BAD_REQUEST,
#             )

#         record.check_out = now
#         record.save(update_fields=["check_out", "updated_at"])

#         duration_seconds = int(
#             (record.check_out - record.check_in).total_seconds()
#         )

#         return Response(
#             {
#                 "message": "Check-out recorded successfully.",
#                 "attendance_id": record.id,
#                 "check_in": record.check_in,
#                 "check_out": record.check_out,
#                 "duration_seconds": duration_seconds,
#             },
#             status=status.HTTP_200_OK,
#         )



class AttendanceCheckOutAPIView(APIView):
    permission_classes = [IsAuthenticated, IsEmployeeRole]
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request):
        # 1. Validate the authenticated employee.
        try:
            employee = Employee.objects.select_related(
                "user"
            ).get(
                user=request.user,
                is_active=True,
                user__is_active=True,
            )
        except Employee.DoesNotExist:
            return Response(
                {"detail": "Active employee profile not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        # 2. Require a fresh face image.
        image = request.FILES.get("image")

        if not image:
            return Response(
                {"detail": "A fresh face image is required for check-out."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if image.content_type not in {
            "image/jpeg",
            "image/png",
            "image/webp",
        }:
            return Response(
                {"detail": "Upload a JPEG, PNG, or WebP image."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if image.size > 5_000_000:
            return Response(
                {"detail": "Image must not exceed 5 MB."},
                status=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            )

        # 3. Check face-verification configuration.
        if (
            not settings.FACE_ENCRYPTION_KEY
            or not settings.FACE_AI_SERVICE_TOKEN
            or not settings.FACE_AI_SERVICE_URL
        ):
            return Response(
                {"detail": "Face verification is not configured."},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        # 4. Retrieve the employee's enrolled face template.
        try:
            template = FaceTemplate.objects.get(employee=employee)
        except FaceTemplate.DoesNotExist:
            return Response(
                {"detail": "Please complete face enrollment first."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        # 5. Decrypt the stored face embedding.
        try:
            encryption = Fernet(
                settings.FACE_ENCRYPTION_KEY.encode()
            )

            stored_embedding = json.loads(
                encryption.decrypt(
                    bytes(template.encrypted_embedding)
                ).decode("utf-8")
            )

            if not isinstance(stored_embedding, list):
                raise ValueError("Invalid stored embedding.")

        except (InvalidToken, ValueError, TypeError):
            return Response(
                {"detail": "Stored face template could not be read."},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

        # 6. Generate an embedding from the fresh image using FastAPI.
        try:
            ai_response = requests.post(
                (
                    f"{settings.FACE_AI_SERVICE_URL.rstrip('/')}"
                    "/internal/embedding"
                ),
                headers={
                    "X-Service-Token": settings.FACE_AI_SERVICE_TOKEN
                },
                files={
                    "image": (
                        image.name,
                        image,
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

        if ai_response.status_code != 200:
            return Response(
                {
                    "detail": (
                        "Face detection or embedding generation failed."
                    )
                },
                status=status.HTTP_422_UNPROCESSABLE_ENTITY,
            )

        # 7. Compare the fresh embedding with the enrolled embedding.
        try:
            result = ai_response.json()
            live_embedding = result["embedding"]

            if result["model_name"] != template.model_name:
                raise ValueError("Recognition model mismatch.")

            if (
                not isinstance(live_embedding, list)
                or len(live_embedding) != 512
                or len(stored_embedding) != 512
            ):
                raise ValueError("Invalid embedding dimensions.")

            if not all(
                isinstance(value, (int, float))
                and not isinstance(value, bool)
                and math.isfinite(value)
                for value in live_embedding + stored_embedding
            ):
                raise ValueError("Invalid embedding values.")

            dot = sum(
                a * b
                for a, b in zip(live_embedding, stored_embedding)
            )

            norm_live = math.sqrt(
                sum(value * value for value in live_embedding)
            )
            norm_stored = math.sqrt(
                sum(value * value for value in stored_embedding)
            )

            if norm_live == 0 or norm_stored == 0:
                raise ValueError("Invalid face embedding.")

            similarity = dot / (norm_live * norm_stored)

        except (ValueError, KeyError, TypeError):
            return Response(
                {"detail": "Face verification could not be completed."},
                status=status.HTTP_422_UNPROCESSABLE_ENTITY,
            )

        # 8. Reject a face that does not match.
        if similarity < settings.FACE_MATCH_THRESHOLD:
            return Response(
                {
                    "detail": "Face does not match the enrolled employee.",
                    "verified": False,
                },
                status=status.HTTP_403_FORBIDDEN,
            )

        # 9. Find and lock today's open attendance record.
        # Locking helps prevent simultaneous duplicate check-outs.
        try:
            with transaction.atomic():
                record = (
                    AttendanceRecord.objects
                    .select_for_update()
                    .filter(
                        employee=employee,
                        work_date=timezone.localdate(),
                        check_out__isnull=True,
                    )
                    .order_by("-check_in")
                    .first()
                )

                if record is None:
                    return Response(
                        {
                            "detail": (
                                "No open attendance record found for today."
                            )
                        },
                        status=status.HTTP_400_BAD_REQUEST,
                    )

                if record.check_in is None:
                    return Response(
                        {
                            "detail": (
                                "The attendance record has no check-in time."
                            )
                        },
                        status=status.HTTP_400_BAD_REQUEST,
                    )

                now = timezone.now()

                if now < record.check_in:
                    return Response(
                        {"detail": "Check-out cannot precede check-in."},
                        status=status.HTTP_400_BAD_REQUEST,
                    )

                record.check_out = now
                record.face_verified = True

                record.save(
                    update_fields=[
                        "check_out",
                        "face_verified",
                        "updated_at",
                    ]
                )

        except Exception:
            # Do not expose database internals to the client.
            # Log the exception in production before returning this response.
            return Response(
                {"detail": "Could not record check-out. Please try again."},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

        duration_seconds = int(
            (record.check_out - record.check_in).total_seconds()
        )

        return Response(
            {
                "message": "Face verified. Check-out recorded successfully.",
                "attendance_id": record.pk,
                "check_in": record.check_in,
                "check_out": record.check_out,
                "duration_seconds": duration_seconds,
                "face_similarity": round(similarity, 4),
                "face_verified": True,
                "liveness_verified": False,
            },
            status=status.HTTP_200_OK,
        )



class MyAttendanceAPIView(generics.ListAPIView):
    serializer_class = AttendanceRecordSerializer
    permission_classes = [IsAuthenticated, IsEmployeeRole]

    def get_queryset(self):
        return (
            AttendanceRecord.objects
            .filter(employee__user=self.request.user)
            .select_related("employee__user", "office")
            .order_by("-work_date", "-check_in")
        )
