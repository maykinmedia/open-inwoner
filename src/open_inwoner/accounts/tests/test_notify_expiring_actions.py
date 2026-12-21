from datetime import date, timedelta

from django.core import mail
from django.test import TestCase, override_settings
from django.urls import reverse

from kombu.utils.json import dumps as celery_dumps

from open_inwoner.accounts.choices import StatusChoices
from open_inwoner.accounts.notifications.actions.notify import (
    collect_notifications_about_expiring_actions,
)
from open_inwoner.accounts.tasks import schedule_user_notifications
from open_inwoner.accounts.tests.factories import ActionFactory, UserFactory
from open_inwoner.configurations.models import SiteConfiguration


@override_settings(ROOT_URLCONF="open_inwoner.cms.tests.urls")
@override_settings(CELERY_TASK_ALWAYS_EAGER=True)
class ExpiringActionsNotificationTest(TestCase):
    def test_collected_notifications_are_json_serializable(self):
        # regression test for #2765
        ActionFactory(end_date=date.today())

        notifications = collect_notifications_about_expiring_actions()

        celery_dumps(notifications)

    def test_send_emails_about_expiring_actions(self):
        harry = UserFactory()
        sally = UserFactory()
        joe = UserFactory()
        schmoe = UserFactory()
        ActionFactory(end_date=date.today(), created_by=harry, is_for=joe)
        ActionFactory(end_date=date.today(), created_by=sally, is_for=schmoe)
        # contrast: no email for user without action
        UserFactory()

        schedule_user_notifications.delay(notify_about="actions", channel="email")

        self.assertEqual(len(mail.outbox), 2)

        email1, email2 = mail.outbox

        for email, recipient in zip([email1, email2], [joe, schmoe]):
            self.assertEqual(
                email.subject, "Acties verlopen vandaag op Open Inwoner Platform"
            )
            html_body = email.alternatives[0][0]
            self.assertIn(reverse("profile:action_list"), html_body)

            self.assertEqual(email.to, [recipient.email])

    def test_no_email_about_expiring_action_when_disabled_by_user(self):
        ActionFactory(end_date=date.today(), created_by__plans_notifications=False)

        schedule_user_notifications.delay(notify_about="actions", channel="email")

        self.assertEqual(len(mail.outbox), 0)

    def test_no_email_about_expiring_actions_when_globally_disabled(self):
        config = SiteConfiguration.get_solo()
        config.notifications_actions_enabled = False
        config.save()

        ActionFactory(end_date=date.today())

        schedule_user_notifications.delay(notify_about="actions", channel="email")

        self.assertEqual(len(mail.outbox), 0)

    def test_no_email_about_action_not_yet_expiring(self):
        ActionFactory(end_date=date.today() + timedelta(days=1))

        schedule_user_notifications.delay(notify_about="actions", channel="email")

        self.assertEqual(len(mail.outbox), 0)

    def test_no_email_about_action_already_expired(self):
        ActionFactory(end_date=date.today() - timedelta(days=1))

        schedule_user_notifications.delay(notify_about="actions", channel="email")

        self.assertEqual(len(mail.outbox), 0)

    def test_no_email_about_closed_action(self):
        ActionFactory(end_date=date.today(), status=StatusChoices.closed)

        schedule_user_notifications.delay(notify_about="actions", channel="email")

        self.assertEqual(len(mail.outbox), 0)

    def test_no_email_about_expiring_action_inactive_user(self):
        ActionFactory(end_date=date.today(), created_by__is_active=False)

        schedule_user_notifications.delay(notify_about="actions", channel="email")

        self.assertEqual(len(mail.outbox), 0)

    def test_no_email_about_deleted_action(self):
        ActionFactory(end_date=date.today(), status=StatusChoices.open, is_deleted=True)

        schedule_user_notifications.delay(notify_about="actions", channel="email")

        self.assertEqual(len(mail.outbox), 0)

    def test_only_active_action_collected_for_user_with_deleted_action(self):
        user = UserFactory()
        active = ActionFactory(
            end_date=date.today(),
            status=StatusChoices.open,
            created_by=user,
            is_for=user,
        )

        for status, is_deleted in [
            (StatusChoices.open, True),
            (StatusChoices.closed, False),
        ]:
            with self.subTest(status=status, is_deleted=is_deleted):
                ActionFactory(
                    end_date=date.today(),
                    status=status,
                    created_by=user,
                    is_for=user,
                    is_deleted=is_deleted,
                )

                notifications = collect_notifications_about_expiring_actions()

                self.assertEqual(
                    notifications, [{"receiver_id": user.pk, "object_ids": [active.pk]}]
                )
