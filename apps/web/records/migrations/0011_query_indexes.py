from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('records', '0010_backstop_constraints'),
    ]

    operations = [
        migrations.AddIndex(
            model_name='appointment',
            index=models.Index(fields=['technician', 'scheduled_start'], name='appt_tech_start_idx'),
        ),
        migrations.AddIndex(
            model_name='job',
            index=models.Index(fields=['status'], name='job_status_idx'),
        ),
    ]
