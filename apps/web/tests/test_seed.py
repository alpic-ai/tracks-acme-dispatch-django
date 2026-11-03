import pytest
from django.contrib.auth import get_user_model
from django.core.management import CommandError, call_command

from accounts.models import ApiToken
from acme_core import JobStatus
from records import seeds
from records.models import InvoiceRecord, Job, Part, StockLevel, Technician

pytestmark = pytest.mark.django_db


@pytest.fixture
def loaded():
    return seeds.load()


def test_the_advertised_counts(loaded):
    assert loaded == {
        "users": 2,
        "technicians": 8,
        "customers": 20,
        "parts": 25,
        "jobs": 40,
    }


def test_every_status_is_represented(loaded):
    by_status = {status: Job.objects.filter(status=status).count() for status in JobStatus}
    assert by_status == {
        JobStatus.REQUESTED: 8,
        JobStatus.SCHEDULED: 8,
        JobStatus.IN_PROGRESS: 6,
        JobStatus.COMPLETED: 6,
        JobStatus.INVOICED: 7,
        JobStatus.CANCELLED: 5,
    }


def test_every_invoiced_job_has_a_record(loaded):
    assert InvoiceRecord.objects.count() == 7
    for record in InvoiceRecord.objects.all():
        assert record.job.status == JobStatus.INVOICED
        assert (
            record.total_cents == sum(line["amount_cents"] for line in record.line_items)
            or record.job.priority == "urgent"
        )


def test_every_seeded_invoice_prices_to_the_same_cents_everywhere(loaded):
    """The oracle table: any implementation loading this seed must produce
    exactly these totals, or its pricing disagrees with the contract."""
    expected = [
        ("Furnace not igniting", 19200, 3897, 25407),
        ("Walk-in cooler icing over", 33120, 6145, 39265),
        ("Compressor short cycling", 18000, 895, 18895),
        ("No hot water", 16800, 3790, 22649),
        ("Hall radiator cold, unit 12", 23040, 0, 23040),
        ("Panel breaker tripping", 30176, 1900, 32076),
        ("Rooftop unit fan noisy", 52800, 1575, 54375),
    ]
    actual = [
        (record.job.title, record.labor_cents, record.parts_cents, record.total_cents)
        for record in InvoiceRecord.objects.select_related("job").order_by("id")
    ]
    assert actual == expected


def test_the_bakery_invoice_is_the_conformance_case(loaded):
    job = Job.objects.get(title="Furnace not igniting")
    record = job.invoice_record
    assert (record.labor_cents, record.parts_cents, record.total_cents) == (19200, 3897, 25407)


def test_the_weekend_surcharge_shows_up_once(loaded):
    job = Job.objects.get(title="Walk-in cooler icing over")
    lines = job.invoice_record.line_items
    weekend_lines = [line for line in lines if line["weekend"]]
    assert len(weekend_lines) == 1
    # 2h at 9000c/h: 28800 marked up, then +15% for the Saturday start.
    assert weekend_lines[0]["amount_cents"] == 33120


def test_stock_reflects_what_the_jobs_consumed(loaded):
    used_igniters = 6  # two furnace jobs at three each
    stock = StockLevel.objects.get(part__sku="IGN-4420")
    assert stock.quantity_on_hand == 14 - used_igniters


def test_a_completed_job_shaped_like_case_4_is_left_to_invoice(loaded):
    job = Job.objects.get(title="Furnace igniter replacement")
    assert job.status == JobStatus.COMPLETED
    assert job.priority == "urgent"


def test_the_benched_technician_keeps_her_history(loaded):
    carla = Technician.objects.get(name="Carla Mendes")
    assert carla.is_active is False
    assert carla.appointments.count() == 2


def test_the_dev_token_authenticates_by_digest(loaded):
    token = ApiToken.objects.get(name="local development")
    assert token.token_hash == ApiToken.digest(seeds.DEV_API_TOKEN)
    assert token.user.is_admin


def test_seed_users_can_log_in(loaded):
    user = get_user_model().objects.get(email="casey@acme-dispatch.example")
    assert user.check_password(seeds.DEV_PASSWORD)


def test_the_command_refuses_to_stomp_data(loaded):
    with pytest.raises(CommandError, match="pass --reset"):
        call_command("seed")


def test_the_command_reset_reloads_from_scratch(loaded):
    call_command("seed", "--reset", verbosity=0)
    assert Job.objects.count() == 40
    assert Part.objects.count() == 25
