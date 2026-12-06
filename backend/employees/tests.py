import json
from types import SimpleNamespace
from unittest.mock import patch

from cryptography.fernet import Fernet
from django.contrib.auth import get_user_model
from django.conf import settings
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from employees.models import Employee, FaceTemplate


@override_settings(
    FACE_ENCRYPTION_KEY=Fernet.generate_key().decode(),
    FACE_AI_SERVICE_TOKEN="test-service-token",
    FACE_AI_SERVICE_URL="http://face-ai",
)
class FaceEnrollmentTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.admin = user_model.objects.create_user(
            username="admin",
            email="admin@example.com",
            password="test-password",
            role="ADMIN",
        )
        self.employee = Employee.objects.create(
            user=user_model.objects.create_user(
                username="employee",
                email="employee@example.com",
                password="test-password",
                role="EMPLOYEE",
            ),
            employee_id="EMP001",
        )
        self.client = APIClient()
        self.client.force_authenticate(self.admin)
        self.image_bytes = b"face image bytes"

    @patch("employees.views.requests.post")
    def test_enrollment_stores_encrypted_image_and_embedding(self, post):
        embedding = [0.0] * 512
        embedding[0] = 1.0
        post.return_value = SimpleNamespace(
            status_code=200,
            json=lambda: {
                "embedding": embedding,
                "model_name": "buffalo_l",
                "model_version": "1",
            },
        )

        response = self.client.post(
            f"/api/employees/{self.employee.pk}/face-enrollment/",
            {
                "image": SimpleUploadedFile(
                    "face.jpg",
                    self.image_bytes,
                    content_type="image/jpeg",
                )
            },
            format="multipart",
        )

        self.assertEqual(response.status_code, 201)
        template = FaceTemplate.objects.get(employee=self.employee)
        self.assertEqual(template.image_content_type, "image/jpeg")
        self.assertEqual(
            response.data["profile_image"],
            f"http://testserver/api/employees/{self.employee.pk}/face-image/",
        )
        encryption = Fernet(settings.FACE_ENCRYPTION_KEY.encode())
        self.assertEqual(
            encryption.decrypt(bytes(template.encrypted_image)),
            self.image_bytes,
        )
        self.assertEqual(
            json.loads(
                encryption.decrypt(
                    bytes(template.encrypted_embedding)
                ).decode()
            ),
            embedding,
        )
        sent_image = post.call_args.kwargs["files"]["image"]
        self.assertEqual(sent_image[1], self.image_bytes)

    def test_face_image_is_available_to_admin_and_employee(self):
        encryption = Fernet(settings.FACE_ENCRYPTION_KEY.encode())
        FaceTemplate.objects.create(
            employee=self.employee,
            encrypted_embedding=encryption.encrypt(
                json.dumps([0.0] * 512).encode("utf-8")
            ),
            encrypted_image=encryption.encrypt(self.image_bytes),
            image_content_type="image/webp",
            model_name="buffalo_l",
        )

        response = self.client.get(
            f"/api/employees/{self.employee.pk}/face-image/"
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.content, self.image_bytes)
        self.assertEqual(response["Content-Type"], "image/webp")
        self.assertEqual(response["Cache-Control"], "private, no-store")

        self.client.force_authenticate(self.employee.user)
        response = self.client.get(
            f"/api/employees/{self.employee.pk}/face-image/"
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.content, self.image_bytes)

    def test_employee_cannot_view_another_employees_face_image(self):
        other_user = get_user_model().objects.create_user(
            username="other-employee",
            email="other@example.com",
            password="test-password",
            role="EMPLOYEE",
        )
        self.client.force_authenticate(other_user)

        response = self.client.get(
            f"/api/employees/{self.employee.pk}/face-image/"
        )

        self.assertEqual(response.status_code, 403)

    def test_face_image_returns_not_found_before_enrollment(self):
        response = self.client.get(
            f"/api/employees/{self.employee.pk}/face-image/"
        )

        self.assertEqual(response.status_code, 404)

# Create your tests here.
