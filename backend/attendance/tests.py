import json
from types import SimpleNamespace
from unittest.mock import patch

from cryptography.fernet import Fernet
from django.contrib.auth import get_user_model
from django.conf import settings
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from attendance.models import AttendanceRecord
from employees.models import Employee, FaceTemplate
from offices.models import OfficeLocation


@override_settings(
    FACE_ENCRYPTION_KEY=Fernet.generate_key().decode(),
    FACE_AI_SERVICE_TOKEN="test-service-token",
    FACE_AI_SERVICE_URL="http://face-ai",
    FACE_MATCH_THRESHOLD=0.45,
)
class FaceAttendanceCheckInTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.employee = Employee.objects.create(
            user=user_model.objects.create_user(
                username="employee",
                email="employee@example.com",
                password="test-password",
                role="EMPLOYEE",
            ),
            employee_id="EMP001",
            office=OfficeLocation.objects.create(
                name="Head office",
                latitude=0,
                longitude=0,
                allowed_radius_meters=100,
            ),
        )
        self.encryption = Fernet(settings.FACE_ENCRYPTION_KEY.encode())
        self.embedding = [0.0] * 512
        self.embedding[0] = 1.0
        FaceTemplate.objects.create(
            employee=self.employee,
            encrypted_embedding=self.encryption.encrypt(
                json.dumps(self.embedding).encode()
            ),
            model_name="buffalo_l",
        )
        self.client = APIClient()
        self.client.force_authenticate(self.employee.user)

    @patch("attendance.views.requests.post")
    def test_matching_face_marks_attendance(self, post):
        post.return_value = SimpleNamespace(
            status_code=200,
            json=lambda: {
                "embedding": self.embedding,
                "model_name": "buffalo_l",
            },
        )

        response = self.client.post(
            "/api/attendance/check-in/",
            {
                "image": SimpleUploadedFile(
                    "check-in.jpg",
                    b"live face image",
                    content_type="image/jpeg",
                ),
                "latitude": "0",
                "longitude": "0",
                "accuracy": "10",
            },
            format="multipart",
        )

        self.assertEqual(response.status_code, 201)
        self.assertTrue(response.data["face_verified"])
        self.assertTrue(response.data["location_verified"])
        self.assertEqual(
            AttendanceRecord.objects.filter(employee=self.employee).count(),
            1,
        )

    @patch("attendance.views.requests.post")
    def test_non_matching_face_does_not_mark_attendance(self, post):
        other_embedding = [0.0] * 512
        other_embedding[1] = 1.0
        post.return_value = SimpleNamespace(
            status_code=200,
            json=lambda: {
                "embedding": other_embedding,
                "model_name": "buffalo_l",
            },
        )

        response = self.client.post(
            "/api/attendance/check-in/",
            {
                "image": SimpleUploadedFile(
                    "check-in.jpg",
                    b"unmatched face image",
                    content_type="image/jpeg",
                ),
                "latitude": "0",
                "longitude": "0",
                "accuracy": "10",
            },
            format="multipart",
        )

        self.assertEqual(response.status_code, 403)
        self.assertFalse(response.data["verified"])
        self.assertFalse(
            AttendanceRecord.objects.filter(employee=self.employee).exists()
        )

# Create your tests here.
