from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from employees.models import Employee
from rest_framework.test import APIClient


class AdminDashboardTests(TestCase):
    def test_dashboard_returns_summary_and_seven_day_overview(self):
        user_model = get_user_model()
        admin = user_model.objects.create_user(
            username="admin",
            password="test-password",
            role=user_model.Role.ADMIN,
        )
        employee_user = user_model.objects.create_user(
            username="employee",
            password="test-password",
        )
        Employee.objects.create(
            user=employee_user,
            employee_id="EMP-001",
        )

        client = APIClient()
        client.force_authenticate(user=admin)

        response = client.get(reverse("attendance-dashboard"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            {
                key: response.json()[key]
                for key in (
                    "active_employees",
                    "present_today",
                    "late_arrivals",
                    "no_attendance",
                )
            },
            {
                "active_employees": 1,
                "present_today": 0,
                "late_arrivals": 0,
                "no_attendance": 1,
            },
        )
        overview = response.json()["attendance_overview"]
        self.assertEqual(len(overview), 7)
        self.assertTrue(
            all(
                set(entry) == {"date", "present", "late"}
                and entry["present"] == 0
                and entry["late"] == 0
                for entry in overview
            )
        )
