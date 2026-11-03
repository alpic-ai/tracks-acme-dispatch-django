from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('records', '0009_stockadjustment_quantity_after'),
    ]

    operations = [
        migrations.AddConstraint(
            model_name='appointment',
            constraint=models.CheckConstraint(condition=models.Q(('scheduled_end__gt', models.F('scheduled_start'))), name='appointment_window_runs_forward'),
        ),
        migrations.AddConstraint(
            model_name='jobpart',
            constraint=models.CheckConstraint(condition=models.Q(('quantity__gt', 0)), name='job_part_quantity_positive'),
        ),
        migrations.AddConstraint(
            model_name='part',
            constraint=models.CheckConstraint(condition=models.Q(('unit_cost_cents__gt', 0)), name='part_cost_positive'),
        ),
        migrations.AddConstraint(
            model_name='part',
            constraint=models.CheckConstraint(condition=models.Q(('unit_price_cents__gte', models.F('unit_cost_cents'))), name='part_price_at_least_cost'),
        ),
        migrations.AddConstraint(
            model_name='stocklevel',
            constraint=models.CheckConstraint(condition=models.Q(('quantity_on_hand__gte', 0)), name='stock_never_negative'),
        ),
        migrations.AddConstraint(
            model_name='technician',
            constraint=models.CheckConstraint(condition=models.Q(('hourly_cost_cents__gt', 0)), name='technician_rate_positive'),
        ),
    ]
