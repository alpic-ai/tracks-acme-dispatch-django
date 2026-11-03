import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('records', '0005_part_stocklevel'),
    ]

    operations = [
        migrations.CreateModel(
            name='JobPart',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('updated_at', models.DateTimeField(auto_now=True)),
                ('quantity', models.IntegerField()),
                ('unit_price_cents', models.IntegerField()),
                ('job', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='job_parts', to='records.job')),
                ('part', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='job_parts', to='records.part')),
            ],
            options={
                'ordering': ['id'],
            },
        ),
    ]
