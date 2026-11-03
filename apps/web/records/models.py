from django.db import models
from django.db.models import F, Q

from acme_core import JobStatus, Priority


class TimestampedModel(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class Job(TimestampedModel):
    customer = models.ForeignKey("Customer", on_delete=models.PROTECT, related_name="jobs")
    title = models.CharField(max_length=160)
    description = models.TextField(null=True, blank=True)
    priority = models.CharField(
        max_length=10,
        choices=[(priority.value, priority.value) for priority in Priority],
        default=Priority.NORMAL,
    )
    status = models.CharField(
        max_length=20,
        choices=[(status.value, status.value) for status in JobStatus],
        default=JobStatus.REQUESTED,
    )

    class Meta:
        ordering = ["id"]
        indexes = [models.Index(fields=["status"], name="job_status_idx")]

    def __str__(self):
        return f"#{self.pk} {self.title}"


class Technician(TimestampedModel):
    name = models.CharField(max_length=120)
    phone = models.CharField(max_length=32, null=True, blank=True)
    skill_tags = models.JSONField(default=list, blank=True)
    hourly_cost_cents = models.IntegerField()
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["id"]
        constraints = [
            models.CheckConstraint(
                condition=Q(hourly_cost_cents__gt=0), name="technician_rate_positive"
            )
        ]

    def __str__(self):
        return self.name


class Appointment(TimestampedModel):
    job = models.ForeignKey("Job", on_delete=models.CASCADE, related_name="appointments")
    technician = models.ForeignKey(
        "Technician", on_delete=models.PROTECT, related_name="appointments"
    )
    scheduled_start = models.DateTimeField()
    scheduled_end = models.DateTimeField()
    completion_notes = models.TextField(null=True, blank=True)

    class Meta:
        ordering = ["scheduled_start", "id"]
        indexes = [
            models.Index(fields=["technician", "scheduled_start"], name="appt_tech_start_idx")
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(scheduled_end__gt=F("scheduled_start")),
                name="appointment_window_runs_forward",
            )
        ]

    def __str__(self):
        return f"{self.technician} @ {self.scheduled_start:%Y-%m-%d %H:%M}"


class Part(TimestampedModel):
    sku = models.CharField(max_length=40, unique=True)
    name = models.CharField(max_length=160)
    unit_cost_cents = models.IntegerField()
    unit_price_cents = models.IntegerField()

    class Meta:
        ordering = ["id"]
        constraints = [
            models.CheckConstraint(
                condition=Q(unit_cost_cents__gt=0), name="part_cost_positive"
            ),
            models.CheckConstraint(
                condition=Q(unit_price_cents__gte=F("unit_cost_cents")),
                name="part_price_at_least_cost",
            ),
        ]

    def __str__(self):
        return f"{self.sku} {self.name}"


class StockLevel(TimestampedModel):
    part = models.OneToOneField("Part", on_delete=models.CASCADE, related_name="stock_level")
    quantity_on_hand = models.IntegerField(default=0)

    class Meta:
        ordering = ["part_id"]
        constraints = [
            models.CheckConstraint(
                condition=Q(quantity_on_hand__gte=0), name="stock_never_negative"
            )
        ]

    def __str__(self):
        return f"{self.part_id}: {self.quantity_on_hand} on hand"


class JobPart(TimestampedModel):
    job = models.ForeignKey("Job", on_delete=models.CASCADE, related_name="job_parts")
    part = models.ForeignKey("Part", on_delete=models.PROTECT, related_name="job_parts")
    quantity = models.IntegerField()
    # The price the customer was quoted; later catalog changes must not restate it.
    unit_price_cents = models.IntegerField()

    class Meta:
        ordering = ["id"]
        constraints = [
            models.CheckConstraint(
                condition=Q(quantity__gt=0), name="job_part_quantity_positive"
            )
        ]

    def __str__(self):
        return f"{self.quantity} x {self.part} on job {self.job_id}"

    @property
    def line_total(self):
        return self.quantity * self.unit_price_cents


class InvoiceRecord(TimestampedModel):
    job = models.OneToOneField("Job", on_delete=models.PROTECT, related_name="invoice_record")
    labor_cents = models.IntegerField()
    parts_cents = models.IntegerField()
    total_cents = models.IntegerField()
    # A frozen snapshot, stored exactly as the API serves it. Recomputing lines
    # from live rows would let a later edit restate a bill that already went out.
    line_items = models.JSONField(default=list)

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return f"invoice for job {self.job_id}: {self.total_cents}c"


class StockAdjustment(TimestampedModel):
    """Every movement on a shelf, whichever door it came through."""

    stock_level = models.ForeignKey(
        "StockLevel", on_delete=models.CASCADE, related_name="adjustments"
    )
    delta = models.IntegerField()
    quantity_after = models.IntegerField()
    note = models.CharField(max_length=200)

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return f"{self.delta:+d} ({self.note})"


class Customer(TimestampedModel):
    name = models.CharField(max_length=160)
    # Optional wire fields are stored as NULL, not "", so they serialize as null.
    contact_email = models.EmailField(null=True, blank=True)
    phone = models.CharField(max_length=32, null=True, blank=True)
    service_address = models.CharField(max_length=240)
    notes = models.TextField(null=True, blank=True)

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return self.name
