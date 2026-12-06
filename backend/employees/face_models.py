
from django.db import models


class FaceTemplate(models.Model):
    employee = models.OneToOneField(
        "employees.Employee",
        on_delete=models.CASCADE,
        related_name="face_template",
    )
    encrypted_embedding = models.BinaryField()
    encrypted_image = models.BinaryField(null=True, blank=True)
    image_content_type = models.CharField(
        max_length=50,
        default="image/jpeg",
    )
    model_name = models.CharField(max_length=100)
    model_version = models.CharField(max_length=50, blank=True)
    enrolled_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Face template for {self.employee.employee_id}"
