import acme_core.enums
import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('records', '0002_technician'),
    ]

    operations = [
        migrations.CreateModel(
            name='Job',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('updated_at', models.DateTimeField(auto_now=True)),
                ('title', models.CharField(max_length=160)),
                ('description', models.TextField(blank=True, null=True)),
                ('priority', models.CharField(choices=[('low', 'low'), ('normal', 'normal'), ('urgent', 'urgent')], default=acme_core.enums.Priority['NORMAL'], max_length=10)),
                ('status', models.CharField(choices=[('requested', 'requested'), ('scheduled', 'scheduled'), ('in_progress', 'in_progress'), ('completed', 'completed'), ('invoiced', 'invoiced'), ('cancelled', 'cancelled')], default=acme_core.enums.JobStatus['REQUESTED'], max_length=20)),
                ('customer', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='jobs', to='records.customer')),
            ],
            options={
                'ordering': ['id'],
            },
        ),
    ]
