
from datetime import date, timedelta
from .pagination import AttendanceReportPagination
from django.utils.dateparse import parse_date

from rest_framework import generics
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated

from accounts.permissions import IsAdminRole
from attendance.models import AttendanceRecord
from attendance.serializers import AttendanceRecordSerializer


from django.db.models import Count, Q
from django.utils import timezone

from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import IsAdminRole
from accounts.models import User
from employees.models import Employee
from attendance.models import AttendanceRecord

import csv

from django.http import HttpResponse
from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView
from rest_framework.exceptions import ValidationError

from accounts.permissions import IsAdminRole
from attendance.models import AttendanceRecord
from django.utils import timezone
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import IsAdminRole
from employees.models import Employee
from attendance.models import AttendanceRecord


class AttendanceReportAPIView(generics.ListAPIView):
    serializer_class = AttendanceRecordSerializer
    permission_classes = [IsAuthenticated, IsAdminRole]
    pagination_class = AttendanceReportPagination

    def get_queryset(self):
        queryset = (
            AttendanceRecord.objects
            .select_related(
                "employee__user",
                "employee__face_template",
                "office",
            )
            .order_by("-work_date", "-check_in")
        )

        employee_id = self.request.query_params.get("employee_id")
        start_date = self.request.query_params.get("start_date")
        end_date = self.request.query_params.get("end_date")
        attendance_status = self.request.query_params.get("status")

        if employee_id:
            queryset = queryset.filter(
                employee__employee_id=employee_id
            )

        
        parsed_start = None
        parsed_end = None

        if start_date:
            parsed_start = parse_date(start_date)
            if parsed_start is None:
                raise ValidationError({
                    "start_date": "Use YYYY-MM-DD format."
                })
            queryset = queryset.filter(work_date__gte=parsed_start)

        if end_date:
            parsed_end = parse_date(end_date)
            if parsed_end is None:
                raise ValidationError({
                    "end_date": "Use YYYY-MM-DD format."
                })
            queryset = queryset.filter(work_date__lte=parsed_end)

        if (
            parsed_start is not None
            and parsed_end is not None
            and parsed_start > parsed_end
        ):
            raise ValidationError({
                "date_range": "start_date must not be after end_date."
            })

        if attendance_status:
            valid_statuses = AttendanceRecord.Status.values
            if attendance_status not in valid_statuses:
                raise ValidationError({
                    "status": f"Choose one of: {', '.join(valid_statuses)}"
                })
            queryset = queryset.filter(status=attendance_status)

        return queryset


class AttendanceDashboardAPIView(APIView):
    permission_classes = [IsAuthenticated, IsAdminRole]

    def get(self, request):
        today = timezone.localdate()

        active_employees = Employee.objects.filter(
            is_active=True,
            user__is_active=True,
        )

        today_records = AttendanceRecord.objects.filter(
            work_date=today
        )

        present_today = today_records.filter(
            status="PRESENT"
        ).count()

        late_today = today_records.filter(
            status="LATE"
        ).count()

        # Count employees who have no attendance record today.
        # Employees marked inactive are excluded.
        employee_ids_with_records = today_records.values_list(
            "employee_id", flat=True
        ).distinct()

        absent_today = active_employees.exclude(
            id__in=employee_ids_with_records
        ).count()

        # Include the last 7 calendar days, including today.
        start_date = today - timedelta(days=6)

        daily_trend = (
            AttendanceRecord.objects.filter(
                work_date__gte=start_date,
                work_date__lte=today,
            )
            .values("work_date")
            .annotate(
                total=Count("id"),
                present=Count("id", filter=Q(status="PRESENT")),
                late=Count("id", filter=Q(status="LATE")),
            )
            .order_by("work_date")
        )

        return Response({
            "summary": {
                "active_employees": active_employees.count(),
                "present_today": present_today,
                "late_today": late_today,
                "absent_today": absent_today,
            },
            "daily_trend": [
                {
                    "date": item["work_date"].isoformat(),
                    "total_records": item["total"],
                    "present": item["present"],
                    "late": item["late"],
                }
                for item in daily_trend
            ],
        })


class AttendanceCSVExportAPIView(APIView):
    permission_classes = [IsAuthenticated, IsAdminRole]

    def get(self, request):
        queryset = AttendanceRecord.objects.select_related(
            "employee",
            "employee__user",
            "office",
        ).order_by("-work_date", "-check_in")

        employee_id = request.query_params.get("employee_id")
        start_date = request.query_params.get("start_date")
        end_date = request.query_params.get("end_date")
        status = request.query_params.get("status")

        if employee_id:
            queryset = queryset.filter(
                employee__employee_id=employee_id
            )

        parsed_start = None
        parsed_end = None

        if start_date:
            parsed_start = self.parse_date(start_date, "start_date")
            queryset = queryset.filter(work_date__gte=parsed_start)

        if end_date:
            parsed_end = self.parse_date(end_date, "end_date")
            queryset = queryset.filter(work_date__lte=parsed_end)

        if (
            parsed_start is not None
            and parsed_end is not None
            and parsed_start > parsed_end
        ):
            raise ValidationError({
                "date_range": "start_date must not be after end_date."
            })

        if status:
            allowed_statuses = {
                choice[0]
                for choice in AttendanceRecord.Status.choices
            }

            if status not in allowed_statuses:
                raise ValidationError({
                    "status": (
                        "Invalid status. Allowed values: "
                        + ", ".join(sorted(allowed_statuses))
                    )
                })

            queryset = queryset.filter(status=status)

        response = HttpResponse(
            content_type="text/csv; charset=utf-8"
        )
        response["Content-Disposition"] = (
            'attachment; filename="attendance_report.csv"'
        )

        # Helps spreadsheet applications recognize UTF-8.
        response.write("\ufeff")

        writer = csv.writer(response)
        writer.writerow([
            "Employee ID",
            "Employee Name",
            "Email",
            "Office",
            "Work Date",
            "Check In",
            "Check Out",
            "Status",
            "Location Verified",
            "Face Verified",
            "Liveness Verified",
        ])

        for record in queryset.iterator(chunk_size=1000):
            user = record.employee.user

            employee_name = (
                user.get_full_name().strip()
                or user.username
            )

            writer.writerow([
                record.employee.employee_id,
                employee_name,
                user.email,
                record.office.name if record.office else "",
                record.work_date.isoformat(),
                (
                    timezone.localtime(record.check_in).isoformat()
                    if record.check_in else ""
                ),
                (
                    timezone.localtime(record.check_out).isoformat()
                    if record.check_out else ""
                ),
                record.status,
                record.location_verified,
                record.face_verified,
                record.liveness_verified,
            ])

        return response

    @staticmethod
    def parse_date(value, field_name):
        from django.utils.dateparse import parse_date

        parsed = parse_date(value)

        if parsed is None:
            raise ValidationError({
                field_name: "Use YYYY-MM-DD format."
            })

        return parsed


class AdminDashboardAPIView(APIView):
    permission_classes = [IsAuthenticated, IsAdminRole]

    def get(self, request):
        today = timezone.localdate()
        start_date = today - timedelta(days=6)

        active_employees = Employee.objects.filter(
            is_active=True,
            user__is_active=True,
        ).count()

        today_records = AttendanceRecord.objects.filter(
            work_date=today,
        )

        present_today = today_records.filter(
            status="PRESENT",
        ).values("employee_id").distinct().count()

        late_arrivals = today_records.filter(
            status="LATE",
        ).values("employee_id").distinct().count()

        employees_with_attendance = today_records.values(
            "employee_id"
        ).distinct().count()

        no_attendance = max(
            active_employees - employees_with_attendance,
            0,
        )

        attendance_overview = []

        for offset in range(7):
            day = start_date + timedelta(days=offset)

            day_records = AttendanceRecord.objects.filter(
                work_date=day,
            )

            attendance_overview.append({
                "date": day.isoformat(),
                "present": day_records.filter(
                    status="PRESENT",
                ).values("employee_id").distinct().count(),
                "late": day_records.filter(
                    status="LATE",
                ).values("employee_id").distinct().count(),
            })

        return Response({
            "active_employees": active_employees,
            "present_today": present_today,
            "late_arrivals": late_arrivals,
            "no_attendance": no_attendance,
            "attendance_overview": attendance_overview,
        })
