from typing import Type

from django.core.checks import CheckMessage, Error
from django.test import TestCase, override_settings

from tracker import models, settings
from tracker.compat import reverse
from tracker.settings import get_footer_links

from .util import today_noon


class TestFooterLinksSettings(TestCase):
    def test_defaults_and_precedence(self):
        self.assertEqual(settings.TRACKER_SHOW_CREDITS, True)
        self.assertEqual(settings.TRACKER_FOOTER_LINKS, [])
        self.assertEqual(get_footer_links(), [])

        with override_settings(TRACKER_PRIVACY_POLICY_URL='https://example.com/p'):
            self.assertEqual(
                get_footer_links(), [('Privacy Policy', 'https://example.com/p')]
            )
            with override_settings(
                TRACKER_FOOTER_LINKS=[('Imprint', 'https://example.com/imprint')]
            ):
                self.assertEqual(
                    get_footer_links(), [('Imprint', 'https://example.com/imprint')]
                )
            with override_settings(TRACKER_FOOTER_LINKS=[]):
                self.assertEqual(get_footer_links(), [])

    def assert_check(
        self,
        code: str,
        cls: Type[CheckMessage] = Error,
        **kwargs,
    ):
        from django.core.checks.registry import registry

        with override_settings(**kwargs):
            errors = registry.run_checks()
            if code[0] == '-':
                self.assertNotIn(
                    code[1:],
                    [e.id for e in errors if cls is None or isinstance(e, cls)],
                )
            else:
                self.assertIn(
                    code,
                    [e.id for e in errors if cls is None or isinstance(e, cls)],
                    msg=f'Could not find `{code}` in {str(errors)}',
                )

    def test_checks(self):
        self.assert_check('tracker.E122', TRACKER_SHOW_CREDITS=1)
        self.assert_check('tracker.E123', TRACKER_FOOTER_LINKS='bad')
        self.assert_check('tracker.E123', TRACKER_FOOTER_LINKS=[('OnlyLabel',)])
        self.assert_check('tracker.E123', TRACKER_FOOTER_LINKS=[('', 'https://a.test')])
        self.assert_check(
            '-tracker.E123',
            TRACKER_FOOTER_LINKS=[
                ('Imprint', '/imprint/'),
                ('Privacy Policy', 'https://example.com/privacy/'),
            ],
        )


class TestFooterLinksViews(TestCase):
    def setUp(self):
        self.event = models.Event.objects.create(
            datetime=today_noon, short='short', name='Short'
        )

    def test_footer_links(self):
        with override_settings(TRACKER_SHOW_CREDITS=True):
            response = self.client.get(reverse('tracker:index_all'))
            self.assertContains(response, 'Running on Django with Python')
            self.assertContains(response, settings.TRACKER_CONTRIBUTORS_URL)

        with override_settings(
            TRACKER_SHOW_CREDITS=False,
            TRACKER_FOOTER_LINKS=[
                ('Impressum', 'https://example.com/impressum'),
                ('Privacy Policy', 'https://example.com/privacy'),
            ],
            TRACKER_PRIVACY_POLICY_URL='https://example.com/ignored-privacy',
        ):
            for url in (
                reverse('tracker:index_all'),
                reverse('tracker:ui:index'),
                reverse('tracker:ui:donate', args=(self.event.short,)),
            ):
                response = self.client.get(url)
                self.assertNotContains(response, 'Running on Django with Python')
                self.assertNotContains(response, settings.TRACKER_CONTRIBUTORS_URL)
                self.assertContains(
                    response,
                    '<a href="https://example.com/impressum">Impressum</a>',
                    html=True,
                )
                self.assertContains(
                    response,
                    '<a href="https://example.com/privacy">Privacy Policy</a>',
                    html=True,
                )
                self.assertNotContains(
                    response,
                    '<a href="https://example.com/ignored-privacy">',
                )

        with override_settings(
            TRACKER_SHOW_CREDITS=False,
            TRACKER_PRIVACY_POLICY_URL='https://example.com/privacy-only',
        ):
            response = self.client.get(reverse('tracker:index_all'))
            self.assertNotContains(response, 'Running on Django with Python')
            self.assertContains(
                response,
                '<a href="https://example.com/privacy-only">Privacy Policy</a>',
                html=True,
            )

        with override_settings(
            TRACKER_SHOW_CREDITS=False,
            TRACKER_FOOTER_LINKS=[],
            TRACKER_PRIVACY_POLICY_URL='https://example.com/privacy-only',
        ):
            response = self.client.get(reverse('tracker:index_all'))
            self.assertNotContains(response, 'Running on Django with Python')
            self.assertNotContains(response, 'https://example.com/privacy-only')
