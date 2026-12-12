import os

from django.core.management.base import BaseCommand

from apps.accounts.models import User
from apps.company.models import CompanyProfile, NumberSequence


class Command(BaseCommand):
    help = "Create the default Vinayaga Engineering Works profile (and optional first admin)."

    def handle(self, *args, **options):
        company, created = CompanyProfile.objects.get_or_create(
            name="Vinayaga Engineering Works",
            defaults={
                "state": "Tamil Nadu",
                "country": "India",
                "email": "bmaha5564@gmail.com",
                # Corrected from the spec's "...MIZ8": checksum only passes with the digit 1.
                # Confirm against your GST certificate, then tick "gstin_verified" in Settings.
                "gstin": "33ARYPB5059M1Z8",
                "gstin_verified": False,
            },
        )
        NumberSequence.objects.get_or_create(
            organization=company, doc_type="invoice", fy_label="", defaults={"prefix": "INV"}
        )
        self.stdout.write(f"Company profile {'created' if created else 'already exists'}.")

        email, password = os.environ.get("SEED_ADMIN_EMAIL"), os.environ.get("SEED_ADMIN_PASSWORD")
        if email and password:
            if User.objects.filter(email__iexact=email).exists():
                self.stdout.write("Admin user already exists.")
            else:
                User.objects.create_user(
                    email=email, password=password, role=User.Role.ADMIN, organization=company
                )
                self.stdout.write(f"Admin user {email} created.")
        else:
            self.stdout.write("SEED_ADMIN_EMAIL / SEED_ADMIN_PASSWORD not set; no user created.")
