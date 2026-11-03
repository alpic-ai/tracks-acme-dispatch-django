import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('records', '0006_jobpart'),
    ]

    operations = [
        migrations.CreateModel(
            name='InvoiceRecord',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('updated_at', models.DateTimeField(auto_now=True)),
                ('labor_cents', models.IntegerField()),
                ('parts_cents', models.IntegerField()),
                ('total_cents', models.IntegerField()),
                ('line_items', models.JSONField(default=list)),
                ('job', models.OneToOneField(on_delete=django.db.models.deletion.PROTECT, related_name='invoice_record', to='records.job')),
            ],
            options={
                'ordering': ['id'],
            },
        ),
    ]
