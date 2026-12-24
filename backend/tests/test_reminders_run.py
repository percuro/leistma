"""The reminder round: who gets what, and when. What there is to say (reminders.due) is replaced."""

import unittest
from datetime import UTC, date, datetime, timedelta
from unittest import mock

from sqlalchemy import update

from app.models.push import SentNotification
from app.models.user import User, UserSession
from app.services import notification_service, reminders
from app.services.reminders import Reminder
from tests.test_push import Device, PushMixin


def utc(*args) -> datetime:
    return datetime(*args, tzinfo=UTC)


def reminder(switch: str = "cancel", ref_id: int = 1) -> Reminder:
    texts = {"de": (f"Titel {switch}", "Text"), "en": (f"Title {switch}", "Body")}
    return Reminder(switch=switch, kind=switch, ref_id=ref_id, texts=texts, url="/fixed")


class ReminderRunTest(PushMixin, unittest.TestCase):
    def setUp(self):
        super().setUp()
        # The logins outlast the dates below (2027)
        with self.db() as db:
            db.execute(update(UserSession).values(expires_at=datetime(2030, 1, 1)))
            db.commit()
        self.occasions: list[Reminder] = [reminder()]
        self.asked: list[tuple[int, date]] = []
        self.failing: set[int] = set()
        patch = mock.patch.object(reminders, "due", self.due)
        patch.start()
        self.addCleanup(patch.stop)

    def due(self, db, user: User, today: date) -> list[Reminder]:
        self.asked.append((user.id, today))
        if user.id in self.failing:
            raise RuntimeError("broken on purpose")
        return self.occasions

    def remind(self, now: datetime) -> list:
        with self.db() as db:
            items = notification_service.run_due(db, now)
            notification_service.push.deliver(db, items)
            return items

    def settings(self, client, **changes):
        response = client.put("/v1/account/notifications", json=changes)
        self.assertEqual(response.status_code, 200, response.text)

    def forget(self):
        with self.db() as db:
            db.query(SentNotification).delete()
            db.commit()

    def titles(self, device: Device) -> list[str]:
        return [message["title"] for message in self.stub.messages(device)]

    def test_message(self):
        self.remind(utc(2026, 11, 24, 8, 0))
        [message] = self.stub.messages(self.alex_device)
        self.assertEqual(message, {"title": "Titel cancel", "body": "Text", "url": "/fixed", "tag": "cancel-1"})

    def test_window_and_catching_up(self):
        self.assertEqual(self.remind(utc(2026, 11, 24, 7, 59)), [])
        self.assertEqual(self.asked, [])
        self.assertEqual(len(self.remind(utc(2026, 11, 24, 8, 0))), 2)
        # Again in the same window, as after a restart: nothing twice, not even asked again
        self.asked.clear()
        self.assertEqual(self.remind(utc(2026, 11, 24, 8, 1)), [])
        self.assertEqual(self.asked, [])
        # A restart that missed 08:00 catches up until 10:59, not later
        self.forget()
        self.assertEqual(self.remind(utc(2026, 11, 24, 11, 0)), [])
        self.assertEqual(len(self.remind(utc(2026, 11, 24, 10, 59))), 2)

    def test_each_person_has_an_hour(self):
        self.settings(self.sam, hour=18)
        self.remind(utc(2026, 11, 24, 8, 0))
        self.assertEqual((len(self.titles(self.alex_device)), len(self.titles(self.sam_device))), (1, 0))
        self.remind(utc(2026, 11, 24, 18, 0))
        self.assertEqual((len(self.titles(self.alex_device)), len(self.titles(self.sam_device))), (1, 1))

    def test_hour_in_the_time_zone_of_the_instance(self):
        with mock.patch.dict("os.environ", {"DEFAULT_TIMEZONE": "Europe/Vienna"}):
            self.assertEqual(self.remind(utc(2026, 11, 24, 6, 59)), [])  # 07:59 in Vienna
            self.assertEqual(len(self.remind(utc(2026, 11, 24, 7, 0))), 2)

    def test_window_past_midnight_belongs_to_the_day_before(self):
        self.settings(self.alex, hour=23)
        self.settings(self.sam, hour=23)
        with mock.patch.dict("os.environ", {"DEFAULT_TIMEZONE": "Europe/Vienna"}):
            self.assertEqual(len(self.remind(utc(2026, 11, 24, 23, 30))), 2)  # 00:30 on the 25th
        self.assertEqual({day for _, day in self.asked}, {date(2026, 11, 24)})

    def test_each_occasion_only_once(self):
        now = utc(2026, 11, 24, 8, 0)
        self.occasions = [reminder(), reminder()]  # named twice in one round
        self.assertEqual(len(self.remind(now)), 2)  # one per device
        self.occasions = [reminder()]
        self.assertEqual(self.remind(now + timedelta(days=1)), [])
        self.occasions = [reminder(), reminder(ref_id=2)]
        self.assertEqual(len(self.remind(now + timedelta(days=2))), 2)
        # A deadline that comes round a year later is still remembered
        self.assertEqual(self.remind(now + timedelta(days=367)), [])

    def test_one_message_per_device(self):
        second = Device("alex-tablet")
        self.subscribe(self.env.client("alex"), second)
        with self.db() as db:
            db.execute(update(UserSession).values(expires_at=datetime(2030, 1, 1)))
            db.commit()
        self.remind(utc(2026, 11, 24, 8, 0))
        self.assertEqual(self.titles(self.alex_device), ["Titel cancel"])
        self.assertEqual(self.titles(second), ["Titel cancel"])

    def test_switched_off(self):
        self.occasions = [reminder("cancel"), reminder("low"), reminder("file")]
        self.settings(self.alex, cancel=False)
        self.settings(self.sam, low=False, file=False)
        self.remind(utc(2026, 11, 24, 8, 0))
        self.assertEqual(self.titles(self.alex_device), ["Titel low", "Titel file"])
        self.assertEqual(self.titles(self.sam_device), ["Titel cancel"])
        # What was switched off counts as not sent: switching it on brings it the next day
        self.stub.sent.clear()
        self.settings(self.alex, cancel=True)
        self.remind(utc(2026, 11, 25, 8, 0))
        self.assertEqual(self.titles(self.alex_device), ["Titel cancel"])

    def test_an_error_for_one_person_does_not_stop_the_others(self):
        self.failing = {self.alex_id}
        with self.assertLogs("app.services.notification_service", "ERROR"):
            self.remind(utc(2026, 11, 24, 8, 0))
        self.assertEqual(self.titles(self.alex_device), [])
        self.assertEqual(self.titles(self.sam_device), ["Titel cancel"])

    def test_language_of_the_device(self):
        self.subscribe(self.sam, self.sam_device, locale="en")
        self.remind(utc(2026, 11, 24, 8, 0))
        self.assertEqual(self.titles(self.alex_device), ["Titel cancel"])
        self.assertEqual(self.titles(self.sam_device), ["Title cancel"])

    def test_locked_and_deleted_accounts_get_nothing(self):
        with self.db() as db:
            db.get(User, self.alex_id).is_active = False
            db.get(User, self.sam_id).deleted_at = datetime(2026, 11, 1)
            db.commit()
        self.assertEqual(self.remind(utc(2026, 11, 24, 8, 0)), [])
        self.assertEqual(self.asked, [])

    def test_expired_logins_get_nothing(self):
        with self.db() as db:
            db.execute(update(UserSession).values(expires_at=datetime(2026, 11, 1)))
            db.commit()
        self.assertEqual(self.remind(utc(2026, 11, 24, 8, 0)), [])

    def test_switched_off_for_the_instance(self):
        with mock.patch.dict("os.environ", {"PUSH": "off"}):
            self.assertEqual(self.remind(utc(2026, 11, 24, 8, 0)), [])
        self.assertEqual(self.asked, [])


if __name__ == "__main__":
    unittest.main()
