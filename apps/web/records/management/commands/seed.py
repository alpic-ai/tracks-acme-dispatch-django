from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from records import seeds
from records.models import Customer, InvoiceRecord, Job, Part, Technician


class Command(BaseCommand):
    help = "Load the fixed development dataset"

    def add_arguments(self, parser):
        parser.add_argument(
            "--reset", action="store_true", help="delete existing rows before seeding"
        )

    def handle(self, *args, **options):
        occupied = (
            Customer.objects.exists()
            or Job.objects.exists()
            or get_user_model().objects.exists()
        )
        if occupied and not options["reset"]:
            raise CommandError("the database already has data; pass --reset to replace it")
        with transaction.atomic():
            if options["reset"]:
                InvoiceRecord.objects.all().delete()
                Job.objects.all().delete()
                Technician.objects.all().delete()
                Part.objects.all().delete()
                Customer.objects.all().delete()
                get_user_model().objects.all().delete()
            counts = seeds.load()
        summary = ", ".join(f"{count} {name}" for name, count in counts.items())
        self.stdout.write(self.style.SUCCESS(f"seeded {summary}"))
