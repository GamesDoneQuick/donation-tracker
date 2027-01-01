from unittest import mock
from urllib.parse import urlencode

import post_office.models
import responses
from django.db import connection
from django.test.utils import CaptureQueriesContext
from paypal.standard.conf import SANDBOX_POSTBACK_ENDPOINT
from paypal.standard.ipn.models import PayPalIPN

from tests import util
from tests.util import APITestCase, create_ipn
from tracker import models, paypalutil, settings
from tracker.compat import reverse


@mock.patch('tracker.tasks.post_donation_to_postbacks')
class TestIPNProcessing(APITestCase):
    def setUp(self):
        super().setUp()
        self.donation = models.Donation.objects.create(
            event=self.event, amount=10, domain='PAYPAL', transactionstate='PENDING'
        )

    def assertDonation(
        self,
        task,
        email,
        ipn_args,
        /,
        *,
        matches=True,
        changes=None,
        donor=None,
        **kwargs,
    ):
        old = self.donation.__dict__
        task.reset_mock()
        self.ipn = create_ipn(self.donation, email, **ipn_args)
        if donor:
            kwargs['donor_id'] = donor.id
        if changes is None:
            changes = matches and bool(kwargs)
        self.donation.refresh_from_db()
        if matches:
            self.assertEqual(self.donation, paypalutil.get_ipn_donation(self.ipn))
        else:
            self.assertIsNone(paypalutil.get_ipn_donation(self.ipn))
            task.delay.assert_not_called()
            task.assert_not_called()
        if changes:
            if not self.ipn.flag:
                if settings.TRACKER_HAS_CELERY:
                    task.delay.assert_called_with(self.donation.id)
                    task.assert_not_called()
                else:
                    task.delay.assert_not_called()
                    task.assert_called_with(self.donation.id)
                self.assertEqual(self.donation.domainId, self.ipn.txn_id)
                self.assertEqual(self.donation.cleared_at, self.ipn.created_at)
            self.assertDictContainsSubset(
                kwargs, self.donation.__dict__, 'Donation state mismatch'
            )
        else:
            self.assertEqual(old, self.donation.__dict__, 'Donation state changed')

    def assertDonor(self, **kwargs):
        self.donation.refresh_from_db()
        donor = self.donation.donor
        self.assertIsNotNone(donor, 'Donation has no donor')
        country = models.Country.objects.filter(
            alpha2=self.ipn.address_country_code
        ).first()
        kwargs.update(
            dict(
                email=self.ipn.payer_email,
                paypalemail=self.ipn.payer_email,
                firstname=self.ipn.first_name,
                lastname=self.ipn.last_name,
                addressstreet=self.ipn.address_street,
                addresscity=self.ipn.address_city,
                addressstate=self.ipn.address_state,
                addresszip=self.ipn.address_zip,
                addresscountry_id=country.id if country else None,
            )
        )
        self.assertDictContainsSubset(kwargs, donor.__dict__, 'Donor state mismatch')

    def test_first_time_donor(self, task):
        self.donation.requestedalias = 'Famous'
        self.donation.save()

        with self.assertTrackerLogs(1):
            self.assertDonation(
                task,
                'doe@example.com',
                dict(
                    first_name='Jesse',
                    last_name='Doe',
                    address_street='123 Standard St',
                    address_city='Metropolis',
                    address_state='NY',
                    address_zip='12345',
                    address_country_code='US',
                ),
                transactionstate='COMPLETED',
            )
            self.assertDonor(
                alias='Famous',
            )

    def test_existing_donor(self, task):
        donor = models.Donor.objects.create(
            email='doe@example.com', paypalemail='doe@example.com'
        )

        self.assertDonation(
            task, donor.paypalemail, {}, transactionstate='COMPLETED', donor=donor
        )

    def test_email_match_is_okay(self, task):
        ipn = PayPalIPN(business='Charity@example.com')
        paypalutil.verify_ipn_recipient_email(ipn, 'charity@example.com')

        ipn = PayPalIPN(receiver_email='ChArItY@example.com')
        paypalutil.verify_ipn_recipient_email(ipn, 'charity@example.com')

    def test_email_mismatch_raises_exception(self, task):
        ipn = create_ipn(
            self.donation, 'doe@example.com', business='notthecharity@example.com'
        )
        with self.assertRaises(paypalutil.SpoofedIPNException):
            paypalutil.verify_ipn_recipient_email(ipn, 'charity@example.com')
        self.assertIsNone(paypalutil.get_ipn_donation(ipn))

        ipn = create_ipn(
            self.donation, 'doe@example.com', receiver_email='notthecharity@example.com'
        )
        with self.assertRaises(paypalutil.SpoofedIPNException):
            paypalutil.verify_ipn_recipient_email(ipn, 'charity@example.com')
        self.assertIsNone(paypalutil.get_ipn_donation(ipn))
        task.assert_not_called()

    def test_amount_mismatch_fails_validation(self, task):
        with self.assertTrackerLogs(3, 'paypal'):
            self.assertDonation(
                task, 'doe@example.com', dict(mc_gross=5), matches=False
            )

    def test_custom_mismatch_fails_validation(self, task):
        create_ipn(
            self.donation, 'doe@example.com', custom=f'{self.donation.id}:deadbeef'
        )
        self.donation.refresh_from_db()

        with (
            self.settings(TRACKER_PAYPAL_ALLOW_OLD_IPN_FORMAT=True),
            self.assertTrackerLogs(3, 'paypal'),
        ):
            self.assertDonation(
                task,
                'doe@example.com',
                dict(custom=f'{self.donation.id}:feedbeef'),
                matches=False,
            )

    def test_flagged(self, task):
        with self.assertTrackerLogs(2, 'paypal'):
            self.assertDonation(
                task, 'doe@example.com', dict(flag=True), transactionstate='FLAGGED'
            )

    def test_flagged_duplicate(self, task):
        donor = models.Donor.objects.create(
            email='doe@example.com', paypalemail='doe@example.com'
        )

        self.assertDonation(
            task, donor.paypalemail, {}, transactionstate='COMPLETED', donor=donor
        )

        with self.assertTrackerLogs(0):
            self.assertDonation(
                task,
                'doe@example.com',
                dict(flag=True, flag_info='Duplicate txn_id.'),
                transactionstate='COMPLETED',
            )

    def test_invalid_signature(self, task):
        custom = self.donation.paypal_signature.split(':', maxsplit=2)
        custom[2] = util.transpose(custom[2])

        with self.assertTrackerLogs(3, 'paypal'):
            self.assertDonation(
                task, 'doe@example.com', dict(custom=':'.join(custom)), matches=False
            )

    def test_signature_mismatch(self, task):
        custom = self.donation.paypal_signature.split(':', maxsplit=2)
        custom[1] = str(self.donation.id + 1)

        with self.assertTrackerLogs(3, 'paypal'):
            self.assertDonation(
                task, 'doe@example.com', dict(custom=':'.join(custom)), matches=False
            )

    def test_use_celery(self, task):
        with self.settings(TRACKER_HAS_CELERY=True):
            self.assertDonation(task, 'doe@example.com', {})

    def test_old_ipn(self, task):
        ipn = create_ipn(
            self.donation, 'doe@example.com', custom=f'{self.donation.id}:deadbeef'
        )

        with self.assertTrackerLogs(4, 'paypal'):
            self.assertDonation(
                task,
                'doe@example.com',
                dict(custom=f'{self.donation.id}:deadbeef'),
                matches=False,
            )
            self.assertIsNone(paypalutil.get_ipn_donation(ipn))

        with self.assertTrackerLogs(0):
            with self.settings(TRACKER_PAYPAL_ALLOW_OLD_IPN_FORMAT=True):
                self.assertDonation(
                    task,
                    'doe@example.com',
                    dict(custom=f'{self.donation.id}:deadbeef'),
                )

            self.assertEqual(
                self.donation, paypalutil.get_ipn_donation(ipn, allow_old_format=True)
            )

        with self.assertTrackerLogs(1, 'paypal'):
            # pathological, donation exists but wrong domain
            self.donation.domain = 'CHIPIN'
            self.donation.save()
            self.assertIsNone(paypalutil.get_ipn_donation(ipn, allow_old_format=True))

        ipn.custom = f'{self.donation.id + 1}:deadbeef'

        with self.assertTrackerLogs(1, 'paypal'):
            # pathological, donation does not exist
            self.assertIsNone(paypalutil.get_ipn_donation(ipn, allow_old_format=True))

    def test_really_old_ipn(self, task):
        # extremely unlikely that IPNs from 2013 are hitting the endpoint, but manually processing them should still
        # work
        ipn = create_ipn(
            self.donation, 'doe@example.com', custom=str(self.donation.event_id)
        )
        self.donation.domainId = ipn.txn_id
        self.donation.save()

        with self.assertTrackerLogs(0):
            self.assertEqual(
                self.donation, paypalutil.get_ipn_donation(ipn, allow_old_format=True)
            )

        self.donation.domainId = reversed(ipn.txn_id)
        self.donation.save()
        with self.assertTrackerLogs(1, 'paypal'):
            self.assertIsNone(paypalutil.get_ipn_donation(ipn, allow_old_format=True))
        task.assert_not_called()

    def test_blank_custom_field(self, task):
        # if a recipient has their IPN callback set to the tracker then ALL transactions will hit the IPN endpoint,
        # so ensure those don't explode

        with self.assertTrackerLogs(3, 'paypal'):
            self.assertDonation(task, 'doe@example.com', dict(custom=''), matches=False)

    def test_locked_event(self, task):
        self.event.locked = True
        self.event.save()

        self.assertDonation(task, 'doe@example.com', {}, matches=True, changes=False)

    def test_scrub_ipn_pii_wipes_fields_and_separates_donors(self, task):
        self.donation.requestedalias = 'Famous'
        self.donation.requestedemail = 'donor@example.com'
        self.donation.save()

        with self.settings(TRACKER_PAYPAL_SCRUB_IPN_PII=True):
            ipn = create_ipn(
                self.donation,
                'Real.Payer@example.com',
                txn_id='TXN1',
                parent_txn_id='ORIGTXN',
                txn_type='web_accept',
                payment_type='instant',
                response='VERIFIED',
                first_name='Jesse',
                last_name='Doe',
                payer_id='PAYER123',
                address_street='123 Standard St',
                address_city='Metropolis',
                address_state='NY',
                address_zip='12345',
                address_country_code='US',
                ipaddress='203.0.113.10',
                query='payer_email=Real.Payer%40example.com',
                memo='Secret note',
            )
            ipn.refresh_from_db()
            self.donation.refresh_from_db()

            self.assertEqual(ipn.payer_email, 'txn1@scrubbed.local')
            self.assertEqual(ipn.parent_txn_id, 'ORIGTXN')
            self.assertEqual(ipn.txn_type, 'web_accept')
            self.assertEqual(ipn.payment_type, 'instant')
            self.assertEqual(ipn.response, 'VERIFIED')
            self.assertEqual(ipn.first_name, '')
            self.assertEqual(ipn.last_name, '')
            self.assertEqual(ipn.payer_id, '')
            self.assertEqual(ipn.address_street, '')
            self.assertEqual(ipn.address_city, '')
            self.assertEqual(ipn.address_state, '')
            self.assertEqual(ipn.address_zip, '')
            self.assertEqual(ipn.address_country_code, '')
            self.assertEqual(ipn.residence_country, '')
            self.assertIsNone(ipn.ipaddress)
            self.assertEqual(ipn.query, '')
            self.assertEqual(ipn.memo, '')
            self.assertEqual(self.donation.transactionstate, 'COMPLETED')
            self.assertEqual(self.donation.donor.paypalemail, 'txn1@scrubbed.local')
            self.assertEqual(self.donation.donor.email, 'donor@example.com')
            self.assertEqual(self.donation.donor.firstname, '')
            self.assertEqual(self.donation.donor.lastname, '')
            self.assertEqual(self.donation.donor.addressstreet, '')

            second_donation = models.Donation.objects.create(
                event=self.event,
                amount=10,
                domain='PAYPAL',
                transactionstate='PENDING',
                requestedemail='donor@example.com',
            )
            ipn2 = create_ipn(
                second_donation,
                'Real.Payer@example.com',
                txn_id='TXN2',
                first_name='Jesse',
                last_name='Doe',
            )
            ipn2.refresh_from_db()
            second_donation.refresh_from_db()
            self.assertNotEqual(second_donation.donor, self.donation.donor)
            self.assertEqual(second_donation.donor.paypalemail, 'txn2@scrubbed.local')
            self.assertEqual(second_donation.donor.email, 'txn2@scrubbed.local')

    def test_scrub_ipn_pii_invalid_and_logged_ipn(self, task):
        with self.settings(TRACKER_PAYPAL_SCRUB_IPN_PII=True):
            ipn = create_ipn(
                self.donation,
                'secret@example.com',
                txn_id='BADTXN',
                flag=True,
                flag_info='Invalid IPN',
                first_name='Jesse',
                ipaddress='203.0.113.10',
                query='payer_email=secret@example.com',
            )
            ipn.refresh_from_db()
            self.donation.refresh_from_db()
            self.assertEqual(ipn.payer_email, 'badtxn@scrubbed.local')
            self.assertEqual(ipn.first_name, '')
            self.assertIsNone(ipn.ipaddress)
            self.assertEqual(ipn.query, '')
            self.assertTrue(ipn.flag)
            self.assertEqual(ipn.flag_info, 'Invalid IPN')
            self.assertEqual(self.donation.transactionstate, 'FLAGGED')

            cancel_donation = models.Donation.objects.create(
                event=self.event, amount=10, domain='PAYPAL', transactionstate='PENDING'
            )
            create_ipn(
                cancel_donation,
                'cancelled@example.com',
                txn_id='CANCELTXN',
                payment_status='Refunded',
                reason_code='refund',
            )
            log_messages = '\n'.join(
                models.Log.objects.values_list('message', flat=True)
            )
            self.assertNotIn('cancelled@example.com', log_messages)
            self.assertIn('canceltxn@scrubbed.local', log_messages)

    def test_scrub_ipn_pii_never_writes_raw_pii_to_db(self, task):
        self.event.paypalemail = 'charity@example.com'
        self.event.save()

        post_data = {
            'txn_id': 'PRE_SAVE_TXN',
            'payment_status': 'Completed',
            'mc_gross': f'{self.donation.amount:.2f}',
            'mc_fee': '0.35',
            'mc_currency': 'USD',
            'business': 'charity@example.com',
            'receiver_email': 'charity@example.com',
            'custom': self.donation.paypal_signature,
            'payer_email': 'Real.Payer@example.com',
            'first_name': 'Jesse',
            'last_name': 'Doe',
            'payer_id': 'PAYER123',
            'address_street': '123 Standard St',
            'address_city': 'Metropolis',
            'address_state': 'NY',
            'address_zip': '12345',
            'address_country_code': 'US',
            'residence_country': 'US',
            'memo': 'Secret note',
            'charset': 'utf-8',
            'test_ipn': '1',
        }

        with (
            self.settings(TRACKER_PAYPAL_SCRUB_IPN_PII=True, PAYPAL_TEST=True),
            responses.RequestsMock() as rsps,
            CaptureQueriesContext(connection) as queries,
        ):
            rsps.add(responses.POST, SANDBOX_POSTBACK_ENDPOINT, body='VERIFIED')
            resp = self.client.post(
                reverse('tracker:paypal-ipn'),
                data=urlencode(post_data),
                content_type='application/x-www-form-urlencoded',
                REMOTE_ADDR='203.0.113.10',
            )

            self.assertEqual(resp.status_code, 200)
            self.assertEqual(len(rsps.calls), 1)
            self.assertIn(
                'Real.Payer%40example.com', rsps.calls[0].request.body.decode()
            )

        all_sql = '\n'.join(q['sql'] for q in queries)
        for pii in (
            'Real.Payer@example.com',
            'real.payer@example.com',
            'Jesse',
            'Doe',
            'PAYER123',
            '123 Standard St',
            'Metropolis',
            '203.0.113.10',
            'Secret note',
        ):
            self.assertNotIn(pii, all_sql)

        self.donation.refresh_from_db()
        ipn = PayPalIPN.objects.get(txn_id='PRE_SAVE_TXN')
        self.assertEqual(ipn.payer_email, 'pre_save_txn@scrubbed.local')
        self.assertIsNone(ipn.ipaddress)
        self.assertEqual(ipn.query, '')
        self.assertEqual(self.donation.transactionstate, 'COMPLETED')

        with (
            self.settings(TRACKER_PAYPAL_SCRUB_IPN_PII=True, PAYPAL_TEST=True),
            responses.RequestsMock() as rsps,
            CaptureQueriesContext(connection) as invalid_queries,
        ):
            rsps.add(responses.POST, SANDBOX_POSTBACK_ENDPOINT, body='INVALID')
            invalid_resp = self.client.post(
                reverse('tracker:paypal-ipn'),
                data=urlencode(
                    {
                        'payment_status': 'Completed',
                        'mc_gross': '10.00',
                        'payer_email': 'Invalid.Payer@example.com',
                        'first_name': 'Mal',
                        'charset': 'utf-8',
                        'test_ipn': '1',
                    }
                ),
                content_type='application/x-www-form-urlencoded',
                REMOTE_ADDR='203.0.113.99',
            )

        self.assertEqual(invalid_resp.status_code, 200)
        invalid_sql = '\n'.join(q['sql'] for q in invalid_queries)
        self.assertNotIn('Invalid.Payer@example.com', invalid_sql)
        self.assertNotIn('invalid.payer@example.com', invalid_sql)
        self.assertNotIn('203.0.113.99', invalid_sql)
        self.assertNotIn('ipn_None', invalid_sql)
        invalid_ipn = PayPalIPN.objects.exclude(pk=ipn.pk).get()
        self.assertTrue(invalid_ipn.flag)
        self.assertRegex(invalid_ipn.payer_email, r'^ipn_[a-f0-9]+@scrubbed\.local$')

    def test_scrub_ipn_pii_sanitizes_txn_id_and_skips_placeholder_autoreplies(
        self, task
    ):
        template = post_office.models.EmailTemplate.objects.create(
            name='donation_receipt',
            subject='Thank you',
            content='Amount: {{ donation.amount }}',
        )
        self.event.donationemailsender = 'donations@example.com'
        self.event.donationemailtemplate = template
        self.event.pendingdonationemailtemplate = template
        self.event.save()

        with self.settings(TRACKER_PAYPAL_SCRUB_IPN_PII=True):
            ipn = create_ipn(
                self.donation,
                'Real.Payer@example.com',
                txn_id='BAD TXN@evil!',
            )
            ipn.refresh_from_db()
            self.assertEqual(ipn.payer_email, 'badtxnevil@scrubbed.local')
            self.assertEqual(post_office.models.Email.objects.count(), 0)

            pending_donation = models.Donation.objects.create(
                event=self.event,
                amount=10,
                domain='PAYPAL',
                transactionstate='PENDING',
            )
            pending_ipn = create_ipn(
                pending_donation,
                'Pending.Payer@example.com',
                txn_id='@@@',
                payment_status='Pending',
                pending_reason='echeck',
            )
            pending_ipn.refresh_from_db()
            self.assertRegex(
                pending_ipn.payer_email, r'^ipn_[a-f0-9]+@scrubbed\.local$'
            )
            self.assertEqual(post_office.models.Email.objects.count(), 0)

            opted_donation = models.Donation.objects.create(
                event=self.event,
                amount=10,
                domain='PAYPAL',
                transactionstate='PENDING',
                requestedemail='real@example.com',
            )
            # Use a Pending IPN here to avoid the pre-existing missing
            # viewutil.get_donation_prize_info call on the COMPLETED email path.
            create_ipn(
                opted_donation,
                'Real.Payer@example.com',
                txn_id='TXN_WITH_EMAIL',
                payment_status='Pending',
                pending_reason='echeck',
            )
            self.assertEqual(
                list(post_office.models.Email.objects.values_list('to', flat=True)),
                [['real@example.com']],
            )
