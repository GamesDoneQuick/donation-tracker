from django.contrib.auth.models import User
from django.template.loader import render_to_string
from django.test import TestCase

from tracker import models
from tracker.compat import reverse

from .util import today_noon


class TestSelfHostedCDNAssets(TestCase):
    def setUp(self):
        self.event = models.Event.objects.create(
            datetime=today_noon, short='short', name='Short'
        )

    def test_no_external_cdn_assets(self):
        user = User.objects.create(username='prize_submitter')
        self.client.force_login(user)

        pages = [
            self.client.get(reverse('tracker:index_all')).content.decode(),
            self.client.get(reverse('tracker:ui:index')).content.decode(),
            self.client.get(
                reverse('tracker:submit_prize', args=(self.event.short,))
            ).content.decode(),
            render_to_string('tracker/paypal_redirect.html', {'form': None}),
        ]

        cdn_hosts = (
            'ajax.googleapis.com',
            'maxcdn.bootstrapcdn.com',
            'fonts.googleapis.com',
            'fonts.gstatic.com',
        )
        for html in pages:
            self.assertIn('/static/gen/', html)
            for host in cdn_hosts:
                self.assertNotIn(host, html)
