from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("employees", "0003_facetemplate"),
    ]

    operations = [
        migrations.AddField(
            model_name="facetemplate",
            name="encrypted_image",
            field=models.BinaryField(blank=True, null=True),
        ),
    ]
