from django.db import migrations, models


def fill_running_balances(apps, schema_editor):
    """Replay each shelf's deltas in order to reconstruct the balance column."""
    StockAdjustment = apps.get_model("records", "StockAdjustment")
    balances = {}
    for row in StockAdjustment.objects.order_by("stock_level_id", "id").iterator():
        balance = balances.get(row.stock_level_id, 0) + row.delta
        balances[row.stock_level_id] = balance
        StockAdjustment.objects.filter(pk=row.pk).update(quantity_after=balance)


class Migration(migrations.Migration):
    dependencies = [
        ("records", "0008_stockadjustment"),
    ]

    operations = [
        migrations.AddField(
            model_name="stockadjustment",
            name="quantity_after",
            field=models.IntegerField(null=True),
        ),
        migrations.RunPython(fill_running_balances, migrations.RunPython.noop),
        migrations.AlterField(
            model_name="stockadjustment",
            name="quantity_after",
            field=models.IntegerField(),
        ),
    ]
