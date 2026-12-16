import os
import subprocess
import sys
from pathlib import Path
from typing import Final

import pytest

PACKAGES: Final = Path(__file__).parents[2] / "packages"
TEST_PATHS: Final = [
    str(PACKAGES / "goatnotify-core" / "tests"),
    str(PACKAGES / "goatnotify-django" / "tests"),
]

CELERY_ENQUEUE: Final = """
from goatnotify_testapp.bootstrap import configure
configure("goatnotify.celery")

from asgiref.sync import async_to_sync
from celery import Celery
from django.core import mail
from goatnotify.celery import CeleryQueue
from goatnotify.django.notifier import default_notifier
from goatnotify_testapp.models import Member
from goatnotify_testapp.notifications import Welcome

app = Celery("goatnotify-boot", broker="memory://")
app.conf.task_always_eager = True
member = Member.objects.create(email="ada@example.com")
notifier = default_notifier(queue=CeleryQueue(app))
async_to_sync(notifier.enqueue)(member, Welcome(plan="pro"))
print(len(mail.outbox))
"""


def run_in_a_fresh_interpreter(code: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(  # noqa: S603
        [sys.executable, "-c", code],
        capture_output=True,
        text=True,
        check=False,
        env={**os.environ, "PYTHONPATH": os.pathsep.join(TEST_PATHS)},
    )


@pytest.mark.parametrize("app", ["goatnotify.celery", "goatnotify.dramatiq"])
def test_django_boots_with_the_queue_app_installed(app: str) -> None:
    completed = run_in_a_fresh_interpreter(
        f"from goatnotify_testapp.bootstrap import configure; configure({app!r})"
    )
    assert completed.returncode == 0, completed.stderr


def test_celery_enqueues_before_anything_imported_the_task_module() -> None:
    completed = run_in_a_fresh_interpreter(CELERY_ENQUEUE)
    assert completed.returncode == 0, completed.stderr
    assert completed.stdout.strip() == "1"
