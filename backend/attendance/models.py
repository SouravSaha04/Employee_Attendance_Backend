from django.conf import settings
from django.db import models


class AttendanceRecord(models.Model):
    class Status(models.TextChoices):
        PRESENT = "PRESENT", "Present"
        LATE = "LATE", "Late"

    employee = models.ForeignKey(
        "employees.Employee",
        on_delete=models.PROTECT,
        related_name="attendance_records",
    )
    work_date = models.DateField()
    check_in = models.DateTimeField(null=True, blank=True)
    check_out = models.DateTimeField(null=True, blank=True)

    status = models.CharField(
        max_length=10,
        choices=Status.choices,
        default=Status.PRESENT,
    )

    office = models.ForeignKey(
        "offices.OfficeLocation",
        on_delete=models.PROTECT,
        related_name="attendance_records",
    )

    check_in_latitude = models.DecimalField(
        max_digits=10, decimal_places=7, null=True, blank=True
    )
    check_in_longitude = models.DecimalField(
        max_digits=10, decimal_places=7, null=True, blank=True
    )
    location_verified = models.BooleanField(default=False)
    face_verified = models.BooleanField(default=False)
    liveness_verified = models.BooleanField(default=False)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-work_date", "-check_in"]

    def __str__(self):
        return f"{self.employee.employee_id} - {self.work_date}"


employee = models.ForeignKey(
    "employees.Employee",
    on_delete=models.PROTECT,
    related_name="attendance_records",
)
work_date = models.DateField()
check_in = models.DateTimeField(null=True, blank=True)
check_out = models.DateTimeField(null=True, blank=True)

office = models.ForeignKey(
    "offices.OfficeLocation",
    on_delete=models.PROTECT,
    related_name="attendance_records",
)

check_in_latitude = models.DecimalField(
    max_digits=10, decimal_places=7, null=True, blank=True
)
check_in_longitude = models.DecimalField(
    max_digits=10, decimal_places=7, null=True, blank=True
)

location_verified = models.BooleanField(default=False)
face_verified = models.BooleanField(default=False)
liveness_verified = models.BooleanField(default=False)

