"""Load a realistic neighbourhood's worth of demo data.

    python manage.py seed_demo            # add demo data (fails if demo users exist)
    python manage.py seed_demo --if-empty # do nothing when any user exists (Docker)
    python manage.py seed_demo --reset    # wipe events and non-admin users first

All times are relative to "now", so there is always an event tonight whose
check-in window is open, one that is full with a waitlist, and so on.
"""

import random
from datetime import datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from django.core.management.base import BaseCommand, CommandError, CommandParser
from django.db import transaction
from django.utils import timezone

from accounts.models import User
from events import services
from events.models import (
    Event,
    EventStaff,
    EventStatus,
    HistoryReason,
    Rsvp,
    RsvpHistory,
    RsvpStatus,
    StaffRole,
    Visibility,
)

DEMO_PASSWORD = "doorlist-demo"  # noqa: S105 - documented demo credential
TZ = "Asia/Kuala_Lumpur"

DEMO_USERS = [
    ("maya@doorlist.test", "Maya Rahman"),  # host
    ("dev@doorlist.test", "Dev Kumar"),  # door staff tonight, hosts board games
    ("sam@doorlist.test", "Sam Lee"),  # guest with tickets
    ("aisha@doorlist.test", "Aisha Noor"),  # another host
]

NEIGHBOURS = [
    "Ahmad Faiz", "Bee Ling", "Chandra Devi", "Daniel Wong", "Elena Cruz", "Farah Aziz",
    "Gopal Nair", "Hui Min", "Irfan Hakim", "Jasmine Teo", "Kavitha Rao", "Lim Wei Jie",
    "Mohd Zaki", "Nurul Izzah", "Oliver Tan", "Priya Menon", "Qistina Amir", "Rajesh Pillai",
    "Siti Hajar", "Tan Mei Ling", "Umar Hassan", "Vanessa Goh", "Wan Adam", "Xavier Lim",
    "Yasmin Karim", "Zul Ariffin", "Grace Chong", "Hafiz Rahim", "Ivy Ng", "Jun Kit",
]  # fmt: skip


class Command(BaseCommand):
    help = "Seed demo accounts, events, RSVPs, waitlists and check-ins."

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("--reset", action="store_true", help="Delete existing data first.")
        parser.add_argument(
            "--if-empty", action="store_true", help="Skip silently when any user already exists."
        )

    def handle(self, *args: Any, **options: Any) -> None:
        if options["if_empty"] and User.objects.exists():
            self.stdout.write("Database already has users; skipping demo seed.")
            return
        if options["reset"]:
            Event.objects.all().delete()
            User.objects.filter(is_superuser=False).delete()
        elif User.objects.filter(email__in=[e for e, _ in DEMO_USERS]).exists():
            raise CommandError("Demo users already exist. Use --reset to start over.")

        random.seed(2026)
        with transaction.atomic():
            self._seed()
        self.stdout.write(self.style.SUCCESS("Demo data ready. Sign in with any demo account:"))
        for email, name in DEMO_USERS:
            self.stdout.write(f"  {email:<22} {DEMO_PASSWORD}   ({name})")

    # ------------------------------------------------------------------

    def _seed(self) -> None:
        maya, dev, sam, aisha = (
            User.objects.create_user(email=email, password=DEMO_PASSWORD, display_name=name)
            for email, name in DEMO_USERS
        )
        neighbours = [
            User.objects.create_user(
                email=f"{name.lower().replace(' ', '.')}@neighbours.test",
                password=DEMO_PASSWORD,
                display_name=name,
            )
            for name in NEIGHBOURS
        ]
        zone = ZoneInfo(TZ)
        local_now = timezone.now().astimezone(zone)

        def at(days: int, hour: int, minute: int = 0) -> datetime:
            """A wall-clock time in Kuala Lumpur, `days` from today."""
            day = (local_now + timedelta(days=days)).date()
            return datetime(day.year, day.month, day.day, hour, minute, tzinfo=zone)

        def next_weekday(weekday: int, at_least: int) -> int:
            """Days until the next given weekday (Mon=0) that is at least `at_least` days away."""
            days = at_least
            while (local_now + timedelta(days=days)).weekday() != weekday:
                days += 1
            return days

        # Tonight's party starts on the next half hour plus 30 minutes, so check-in is open.
        tonight = local_now.replace(second=0, microsecond=0)
        tonight += timedelta(minutes=(30 - tonight.minute % 30) % 30 + 30)

        # 1. Tonight: check-in is open, a few people have arrived already.
        street_party = services.create_event(
            maya,
            {
                "title": "Jalan Mawar Street Party",
                "description": "Road closed to traffic while it is on. Satay, a bouncy castle "
                "for the kids and a live band from the neighbourhood. Bring a dish to share "
                "if you can!",
                "venue": "Jalan Mawar 3 (between no. 12 and no. 40)",
                "starts_at": tonight,
                "ends_at": tonight + timedelta(hours=4),
                "timezone": TZ,
                "capacity": 40,
                "max_plus_ones": 3,
                "visibility": Visibility.PUBLIC,
            },
        )
        EventStaff.objects.create(event=street_party, user=dev, role=StaffRole.DOOR)
        EventStaff.objects.create(event=street_party, user=aisha, role=StaffRole.COHOST)
        services.create_rsvp(street_party.id, sam, plus_ones=1, note="Bringing kuih!")
        for person in neighbours[:24]:
            services.create_rsvp(street_party.id, person, plus_ones=random.choice([0, 0, 1, 2]))
        for rsvp in Rsvp.objects.filter(event=street_party, user__in=neighbours[:6]):
            services.check_in(street_party.id, dev, rsvp_id=rsvp.id)
        services.cancel_rsvp(street_party.id, neighbours[12])  # frees seats for the queue

        # 2. Full, with a waitlist (Sam is #2).
        park_run = services.create_event(
            maya,
            {
                "title": "Sunday Park Run & Kopi",
                "description": "Easy 5 km loop around the lake, then kopi at the stall by the "
                "car park. All paces welcome; we wait for the last runner.",
                "venue": "Taman Tasik Permaisuri, main gate",
                "starts_at": at(sunday := next_weekday(6, 3), 7),
                "ends_at": at(sunday, 9),
                "timezone": TZ,
                "capacity": 12,
                "max_plus_ones": 1,
                "rsvp_deadline": at(sunday - 1, 21),
                "visibility": Visibility.PUBLIC,
            },
        )
        # Nine parties fill all twelve seats exactly.
        for person, plus in zip(neighbours[6:15], [1, 0, 0, 1, 0, 0, 0, 1, 0], strict=True):
            services.create_rsvp(park_run.id, person, plus_ones=plus)
        services.create_rsvp(park_run.id, neighbours[28])  # waitlist #1
        services.create_rsvp(park_run.id, sam)  # waitlist #2
        services.create_rsvp(park_run.id, neighbours[29], plus_ones=1)  # waitlist #3

        # 3. Another host's event Sam hasn't RSVPed to yet.
        coding = services.create_event(
            aisha,
            {
                "title": "Kids' Coding Club Open Day",
                "description": "Scratch and micro:bit taster sessions for ages 8-14. Parents "
                "welcome to stay; laptops provided.",
                "venue": "Community Hall, Block C, Level 1",
                "starts_at": at(saturday := next_weekday(5, 7), 10),
                "ends_at": at(saturday, 13),
                "timezone": TZ,
                "capacity": 30,
                "max_plus_ones": 3,
                "visibility": Visibility.PUBLIC,
            },
        )
        for person in neighbours[:9]:
            services.create_rsvp(coding.id, person, plus_ones=random.choice([1, 2]))

        # 4. Unlisted: residents only, fixed invite code for the demo.
        agm = services.create_event(
            maya,
            {
                "title": "Residents' Association AGM",
                "description": "Annual general meeting: treasurer's report, guard-house upgrade "
                "vote and committee elections. Residents only.",
                "venue": "Surau Al-Hidayah meeting room",
                "starts_at": at(14, 20),
                "ends_at": at(14, 22),
                "timezone": TZ,
                "capacity": 80,
                "max_plus_ones": 0,
                "rsvp_deadline": at(12, 23, 59),
                "visibility": Visibility.UNLISTED,
            },
        )
        Event.objects.filter(pk=agm.pk).update(invite_code="DESAAGM7")
        for person in neighbours[10:24]:
            services.create_rsvp(agm.id, person, invite_code="DESAAGM7")

        # 5. Dev hosts too, so the door-staff account has its own event.
        board_games = services.create_event(
            dev,
            {
                "title": "Board Game Night at The Hive",
                "description": "Catan, Codenames and whatever you bring. Beginners welcome.",
                "venue": "The Hive Cafe, 2nd floor",
                "starts_at": at(3, 19, 30),
                "ends_at": at(3, 22, 30),
                "timezone": TZ,
                "capacity": 16,
                "max_plus_ones": 1,
                "visibility": Visibility.PUBLIC,
            },
        )
        services.create_rsvp(board_games.id, sam)
        for person in neighbours[12:20]:
            services.create_rsvp(board_games.id, person)

        # 6. A cancelled event shows up in history.
        durian = services.create_event(
            aisha,
            {
                "title": "Durian Feast",
                "description": "Postponed: the supplier's harvest came in late.",
                "venue": "Aisha's porch, no. 18",
                "starts_at": at(6, 17),
                "ends_at": at(6, 19),
                "timezone": TZ,
                "capacity": 20,
                "max_plus_ones": 2,
                "visibility": Visibility.PUBLIC,
            },
        )
        services.create_rsvp(durian.id, sam)
        services.cancel_event(durian.id, aisha)

        # 7. A past event with attendance, written directly (services refuse the past).
        self._past_event(maya, sam, neighbours, at(-20, 8))

    def _past_event(self, host: User, sam: User, people: list[User], start: datetime) -> None:
        event = Event.objects.create(
            host=host,
            title="Year-End Gotong-Royong",
            description="Clean-up of the playground and drains, followed by nasi lemak.",
            venue="Playground, Jalan Mawar 5",
            starts_at=start,
            ends_at=start + timedelta(hours=3),
            timezone=TZ,
            capacity=40,
            max_plus_ones=1,
            invite_code="GTRYNG26",
            status=EventStatus.PUBLISHED,
        )
        for index, person in enumerate([sam, *people[:15]]):
            arrived = index % 4 != 3
            rsvp = Rsvp.objects.create(
                event=event,
                user=person,
                status=RsvpStatus.CHECKED_IN if arrived else RsvpStatus.GOING,
                ticket_code=f"PAST{index:02d}".replace("0", "A").replace("1", "B"),
                checked_in_at=start + timedelta(minutes=5 * index) if arrived else None,
                checked_in_by=host if arrived else None,
            )
            RsvpHistory.objects.create(
                rsvp=rsvp,
                from_status=None,
                to_status="going",
                plus_ones=0,
                actor=person,
                reason="rsvp",
            )
            if arrived:
                RsvpHistory.objects.create(
                    rsvp=rsvp,
                    from_status="going",
                    to_status="checked_in",
                    plus_ones=0,
                    actor=host,
                    reason=HistoryReason.CHECKED_IN,
                )
