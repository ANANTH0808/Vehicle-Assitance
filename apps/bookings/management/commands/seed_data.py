"""
Management command: python manage.py seed_data
Creates realistic demo data for manual QA and development.
"""
import random
from decimal import Decimal
from django.core.management.base import BaseCommand
from django.contrib.auth import get_user_model
from django.utils import timezone

from apps.mechanics.models import MechanicProfile
from apps.bookings.models import ServiceRequest, Review
from apps.payments.models import Payment

User = get_user_model()

CUSTOMERS = [
    {"name": "Ravi Kumar",    "email": "ravi@demo.com",   "phone": "9100000001"},
    {"name": "Priya Sharma",  "email": "priya@demo.com",  "phone": "9100000002"},
    {"name": "Arjun Nair",    "email": "arjun@demo.com",  "phone": "9100000003"},
    {"name": "Sneha Reddy",   "email": "sneha@demo.com",  "phone": "9100000004"},
    {"name": "Vikram Singh",  "email": "vikram@demo.com", "phone": "9100000005"},
]

MECHANICS = [
    {
        "name": "Suresh Auto",     "email": "suresh@demo.com",  "phone": "9200000001",
        "vehicle_types_supported": "two_wheeler", "experience_years": 8,
        "bio": "Specialist in two-wheelers — Hero, Bajaj, TVS, Honda",
        "lat": 12.9716, "lng": 77.5946, "verified": True, "available": True,
        "rating": Decimal("4.8"), "total_jobs": 312,
    },
    {
        "name": "Karthik Motors",  "email": "karthik@demo.com", "phone": "9200000002",
        "vehicle_types_supported": "four_wheeler", "experience_years": 12,
        "bio": "Maruti, Hyundai, Tata certified technician",
        "lat": 12.9352, "lng": 77.6245, "verified": True, "available": True,
        "rating": Decimal("4.6"), "total_jobs": 475,
    },
    {
        "name": "Ramesh Road Aid", "email": "ramesh@demo.com",  "phone": "9200000003",
        "vehicle_types_supported": "all", "experience_years": 6,
        "bio": "All vehicle types, 24/7 breakdown assistance",
        "lat": 12.9558, "lng": 77.6013, "verified": True, "available": False,
        "rating": Decimal("4.5"), "total_jobs": 198,
    },
    {
        "name": "Anil Quick Fix",  "email": "anil@demo.com",    "phone": "9200000004",
        "vehicle_types_supported": "two_wheeler,four_wheeler", "experience_years": 4,
        "bio": "Puncture repair and battery jump-start specialist",
        "lat": 13.0827, "lng": 80.2707, "verified": True, "available": True,
        "rating": Decimal("4.3"), "total_jobs": 89,
    },
    {
        "name": "Deepak New Guy",  "email": "deepak@demo.com",  "phone": "9200000005",
        "vehicle_types_supported": "two_wheeler", "experience_years": 1,
        "bio": "New mechanic — building experience",
        "lat": 12.9716, "lng": 77.5946, "verified": False, "available": False,
        "rating": Decimal("0.0"), "total_jobs": 0,
    },
]

LOCATIONS = [
    (12.9716, 77.5946, "MG Road, Bengaluru"),
    (12.9352, 77.6245, "Koramangala 5th Block, Bengaluru"),
    (12.9558, 77.6013, "Indiranagar 100ft Road, Bengaluru"),
    (13.0827, 80.2707, "Anna Nagar, Chennai"),
    (13.0052, 80.2574, "T Nagar, Chennai"),
]

REQUESTS_SPEC = [
    # (vehicle_type, issue_type, status, price, has_review)
    ("two_wheeler",  "flat_tyre",        "completed", 350,  True),
    ("four_wheeler", "battery_dead",     "completed", 600,  True),
    ("two_wheeler",  "engine_trouble",   "completed", 800,  False),
    ("four_wheeler", "flat_tyre",        "completed", 450,  True),
    ("two_wheeler",  "fuel_empty",       "completed", 200,  False),
    ("four_wheeler", "overheating",      "in_progress", None, False),
    ("two_wheeler",  "accident_tow",     "accepted",    None, False),
    ("four_wheeler", "other",            "requested",   None, False),
    ("two_wheeler",  "flat_tyre",        "requested",   None, False),
    ("four_wheeler", "battery_dead",     "cancelled",   None, False),
]


class Command(BaseCommand):
    help = "Seed demo data: customers, mechanics, service requests, payments"

    def add_arguments(self, parser):
        parser.add_argument("--flush", action="store_true",
                            help="Delete all existing seed users before creating")

    def handle(self, *args, **options):
        if options["flush"]:
            self._flush()

        customers = self._make_customers()
        mechanics = self._make_mechanics()
        self._make_requests(customers, mechanics)

        self.stdout.write(self.style.SUCCESS(
            f"\nSeed complete: {len(customers)} customers, {len(mechanics)} mechanics, "
            f"{len(REQUESTS_SPEC)} service requests created.\n"
            f"\nLogin credentials (all passwords): Demo@1234\n"
            f"  Customer:  ravi@demo.com\n"
            f"  Mechanic:  suresh@demo.com  (verified, online)\n"
            f"  Unverified:deepak@demo.com\n"
            f"  Admin:     admin@demo.com   (password: Admin@1234)\n"
        ))

    def _flush(self):
        emails = [u["email"] for u in CUSTOMERS + MECHANICS] + ["admin@demo.com"]
        deleted, _ = User.objects.filter(email__in=emails).delete()
        self.stdout.write(f"Flushed {deleted} existing seed users.")

    def _make_customers(self):
        users = []
        for d in CUSTOMERS:
            u, created = User.objects.get_or_create(
                email=d["email"],
                defaults={"name": d["name"], "phone": d["phone"]},
            )
            if created:
                u.set_password("Demo@1234")
                u.save()
            users.append(u)
        self.stdout.write(f"  Customers : {len(users)}")
        return users

    def _make_mechanics(self):
        users = []
        for d in MECHANICS:
            u, created = User.objects.get_or_create(
                email=d["email"],
                defaults={
                    "name": d["name"], "phone": d["phone"],
                    "role": User.Role.MECHANIC,
                },
            )
            if created:
                u.set_password("Demo@1234")
                u.save()

            prof, _ = MechanicProfile.objects.get_or_create(user=u)
            prof.vehicle_types_supported = d["vehicle_types_supported"]
            prof.experience_years = d["experience_years"]
            prof.bio = d["bio"]
            prof.is_verified = d["verified"]
            prof.is_available = d["available"]
            prof.rating = d["rating"]
            prof.total_jobs = d["total_jobs"]
            if d["available"]:
                prof.current_latitude  = Decimal(str(d["lat"]))
                prof.current_longitude = Decimal(str(d["lng"]))
            prof.save()
            users.append(u)

        # Admin superuser
        if not User.objects.filter(email="admin@demo.com").exists():
            User.objects.create_superuser(email="admin@demo.com", password="Admin@1234")

        self.stdout.write(f"  Mechanics : {len(users)}")
        return users

    def _make_requests(self, customers, mechanics):
        verified = [m for m in mechanics if m.mechanic_profile.is_verified]
        count = 0
        for i, spec in enumerate(REQUESTS_SPEC):
            v_type, issue, status, price, has_review = spec
            cust = customers[i % len(customers)]
            lat, lng, addr = LOCATIONS[i % len(LOCATIONS)]

            # skip if already exists (idempotent re-runs)
            if ServiceRequest.objects.filter(
                customer=cust, issue_type=issue, status=status
            ).exists():
                continue

            mech = verified[i % len(verified)] if status != "requested" else None

            sr = ServiceRequest.objects.create(
                customer=cust,
                mechanic=mech,
                vehicle_type=v_type,
                issue_type=issue,
                description=f"Demo {issue.replace('_', ' ')} near {addr}",
                status=status,
                user_latitude=Decimal(str(lat)),
                user_longitude=Decimal(str(lng)),
                user_address=addr,
                price=Decimal(str(price)) if price else None,
                is_paid=status == "completed" and price is not None,
            )

            if status == "completed" and price:
                method = Payment.Method.CASH if i % 2 == 0 else Payment.Method.RAZORPAY
                Payment.objects.create(
                    service_request=sr,
                    amount=Decimal(str(price)),
                    method=method,
                    status=Payment.Status.SUCCESS,
                    razorpay_order_id=f"order_DEMO{i:04d}" if method == Payment.Method.RAZORPAY else "",
                    razorpay_payment_id=f"pay_DEMO{i:04d}" if method == Payment.Method.RAZORPAY else "",
                )
                if mech and has_review:
                    Review.objects.get_or_create(
                        service_request=sr,
                        defaults={
                            "customer": cust,
                            "mechanic": mech,
                            "rating": random.choice([4, 5]),
                            "comment": random.choice([
                                "Very quick response, fixed in 20 mins!",
                                "Professional and fair pricing.",
                                "Great service, highly recommended.",
                                "Came on time, problem solved.",
                            ]),
                        },
                    )

            count += 1

        self.stdout.write(f"  Requests  : {count} created")
