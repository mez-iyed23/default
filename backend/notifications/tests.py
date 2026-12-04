"""Tests des notifications in-app."""

from __future__ import annotations

from django.test import TestCase

from core.testing import P1APITestCase
from notifications.models import Notification
from notifications.services import (
    mark_all_read,
    notify,
    notify_many,
    unread_count,
)


class NotificationServiceTests(TestCase):
    def setUp(self):
        from django.contrib.auth import get_user_model

        self.user = get_user_model().objects.create_user(
            matricule="NOT001",
            password="MotDePasse!2026",
            first_name="Notif",
            last_name="Test",
        )
        self.other = get_user_model().objects.create_user(
            matricule="NOT002",
            password="MotDePasse!2026",
            first_name="Autre",
            last_name="Test",
        )

    def test_notify_creates_unread_notification(self):
        notification, created = notify(
            recipient=self.user, title="Titre", message="Message"
        )
        self.assertTrue(created)
        self.assertFalse(notification.is_read)
        self.assertEqual(unread_count(self.user), 1)

    def test_dedup_key_prevents_duplicates(self):
        first, created_first = notify(
            recipient=self.user, title="T", message="M", dedup_key="cle-1"
        )
        second, created_second = notify(
            recipient=self.user, title="T", message="M", dedup_key="cle-1"
        )
        self.assertTrue(created_first)
        self.assertFalse(created_second)
        self.assertEqual(first.pk, second.pk)
        self.assertEqual(Notification.objects.filter(recipient=self.user).count(), 1)

    def test_notify_many_targets_each_recipient_once(self):
        created = notify_many(
            [self.user, self.other, self.user], title="T", message="M"
        )
        self.assertEqual(len(created), 2)
        self.assertEqual(Notification.objects.count(), 2)

    def test_mark_read_and_mark_all_read(self):
        notify(recipient=self.user, title="T1", message="M")
        notify(recipient=self.user, title="T2", message="M")
        self.assertEqual(unread_count(self.user), 2)
        self.assertEqual(mark_all_read(self.user), 2)
        self.assertEqual(unread_count(self.user), 0)

    def test_missing_recipient_is_rejected(self):
        from core.exceptions import ValidationError

        with self.assertRaises(ValidationError):
            notify(recipient=None, title="T", message="M")


class NotificationAPITests(P1APITestCase):
    def setUp(self):
        # Sans rôle à la création : ``assign_role`` génère lui-même une
        # notification, ce qui fausserait les compteurs ci-dessous.
        self.user = self.make_user("NOT100")
        self.other = self.make_user("NOT101")
        notify(recipient=self.user, title="Pour moi", message="M")
        notify(recipient=self.other, title="Pour un autre", message="M")

    def test_only_own_notifications_are_listed(self):
        self.authenticate(self.user)
        response = self.client.get("/api/v1/notifications/")
        self.assertEqual(response.status_code, 200)
        results = response.json()["results"]
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["title"], "Pour moi")

    def test_cannot_read_another_users_notification(self):
        foreign = Notification.objects.get(recipient=self.other)
        self.authenticate(self.user)
        response = self.client.get(f"/api/v1/notifications/{foreign.pk}/")
        self.assertEqual(response.status_code, 404)

    def test_mark_read_endpoint(self):
        notification = Notification.objects.get(recipient=self.user)
        self.authenticate(self.user)
        response = self.client.post(f"/api/v1/notifications/{notification.pk}/read/")
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["is_read"])
        notification.refresh_from_db()
        self.assertIsNotNone(notification.read_at)

    def test_mark_all_and_unread_count(self):
        self.authenticate(self.user)
        response = self.client.post("/api/v1/notifications/read-all/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["updated"], 1)
        response = self.client.get("/api/v1/notifications/unread-count/")
        self.assertEqual(response.json()["unread"], 0)
