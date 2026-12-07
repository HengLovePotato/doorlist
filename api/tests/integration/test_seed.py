from io import StringIO

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError

from accounts.models import User
from events import services
from events.models import Event, Rsvp

pytestmark = [pytest.mark.integration, pytest.mark.django_db]


def test_seed_builds_a_usable_demo() -> None:
    out = StringIO()
    call_command("seed_demo", stdout=out)
    assert "sam@doorlist.test" in out.getvalue()

    sam = User.objects.get(email="sam@doorlist.test")
    assert sam.check_password("doorlist-demo")

    tonight = Event.objects.get(title="Jalan Mawar Street Party")
    assert services.stats_for(tonight).checked_in > 0
    assert services.role_for(tonight, User.objects.get(email="dev@doorlist.test")) == "door"

    park_run = Event.objects.get(title="Sunday Park Run & Kopi")
    assert services.stats_for(park_run).available == 0
    assert services.waitlist_position(Rsvp.objects.get(event=park_run, user=sam)) == 2

    assert Event.objects.get(invite_code="DESAAGM7").visibility == "unlisted"


def test_seed_is_safe_to_rerun() -> None:
    call_command("seed_demo", stdout=StringIO())
    users = User.objects.count()

    out = StringIO()
    call_command("seed_demo", "--if-empty", stdout=out)
    assert "skipping" in out.getvalue()
    assert User.objects.count() == users

    with pytest.raises(CommandError):
        call_command("seed_demo", stdout=StringIO())

    call_command("seed_demo", "--reset", stdout=StringIO())
    assert User.objects.count() == users
