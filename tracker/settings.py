from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.checks import Error, Info, Warning, register
from django.core.exceptions import ValidationError
from django.core.files.storage import InvalidStorageError
from django.core.validators import EmailValidator
from django.db import OperationalError

DEFAULT_DONATE_FORM_CONFIG = {
    'amount_presets': [25, 50, 75, 100, 250, 500],
    'title': 'Thank You For Your Donation',
    'subtitle': '100% of your donation goes directly to {receiver_name}.',
    'alias_label': 'Preferred Name/Alias',
    'alias_hint': 'Leave blank to donate anonymously',
    'amount_hint': (
        'Minimum donation is **{minimum_donation}**  \n'
        'Maximum donation is **{maximum_donation}**'
    ),
    'comment_label': 'Leave a Comment?',
    'comment_hint': (
        'Please refrain from offensive language or hurtful remarks. '
        'All donation comments are screened and will be removed from the '
        'website if deemed unacceptable.'
    ),
    'incentives_intro': (
        'Donation incentives can be used to add bonus runs to the schedule and '
        'influence choices by runners. Would you like to put your donation '
        'towards an incentive?'
    ),
    'incentives_disclaimer': '',
    'submit_header': 'Donate!',
    'submit_disclaimer': '',
}


# noinspection PyPep8Naming
class TrackerSettings(object):
    @property
    def TRACKER_HAS_CELERY(self):
        return getattr(
            settings, 'TRACKER_HAS_CELERY', getattr(settings, 'HAS_CELERY', False)
        )

    @property
    def TRACKER_GIANTBOMB_API_KEY(self):
        return getattr(
            settings,
            'TRACKER_GIANTBOMB_API_KEY',
            getattr(settings, 'GIANTBOMB_API_KEY', ''),
        )

    @property
    def TRACKER_PRIVACY_POLICY_URL(self):
        return getattr(
            settings,
            'TRACKER_PRIVACY_POLICY_URL',
            getattr(settings, 'PRIVACY_POLICY_URL', ''),
        )

    @property
    def TRACKER_SWEEPSTAKES_URL(self):
        # TODO: fix the test suite so that this can be more canonical
        return (
            getattr(settings, 'TRACKER_SWEEPSTAKES_URL', '')
            or getattr(settings, 'SWEEPSTAKES_URL', '')
            or ''
        )

    @property
    def TRACKER_PAGINATION_LIMIT(self):
        return getattr(settings, 'TRACKER_PAGINATION_LIMIT', 500)

    @property
    def TRACKER_LOGO(self):
        return getattr(settings, 'TRACKER_LOGO', '')

    @property
    def TRACKER_DONATE_FORM(self):
        custom = getattr(settings, 'TRACKER_DONATE_FORM', None)
        if custom is None:
            return {
                **DEFAULT_DONATE_FORM_CONFIG,
                'amount_presets': list(DEFAULT_DONATE_FORM_CONFIG['amount_presets']),
            }
        if not isinstance(custom, dict):
            return custom
        return {
            **DEFAULT_DONATE_FORM_CONFIG,
            'amount_presets': list(DEFAULT_DONATE_FORM_CONFIG['amount_presets']),
            **custom,
        }

    @property
    def TRACKER_ENABLE_BROWSABLE_API(self):
        return getattr(settings, 'TRACKER_ENABLE_BROWSABLE_API', settings.DEBUG)

    @property
    def TRACKER_CONTRIBUTORS_URL(self):
        return getattr(
            settings,
            'TRACKER_CONTRIBUTORS_URL',
            'https://github.com/GamesDoneQuick/donation-tracker/graphs/contributors',
        )

    @property
    def TRACKER_PAYPAL_MAX_DONATE_AGE(self):
        return getattr(settings, 'TRACKER_PAYPAL_MAX_DONATE_AGE', 60)

    @property
    def TRACKER_PAYPAL_SIGNATURE_PREFIX(self):
        return getattr(settings, 'TRACKER_PAYPAL_SIGNATURE_PREFIX', 'tracker')

    @property
    def TRACKER_PAYPAL_ALLOW_OLD_IPN_FORMAT(self):
        return getattr(settings, 'TRACKER_PAYPAL_ALLOW_OLD_IPN_FORMAT', False)

    @property
    def TRACKER_PAYPAL_MAXIMUM_AMOUNT(self):
        # https://www.paypal.com/us/brc/article/understanding-account-limitations
        return getattr(settings, 'TRACKER_PAYPAL_MAXIMUM_AMOUNT', 60000)

    @property
    def TRACKER_REGISTRATION_FROM_EMAIL(self):
        return getattr(
            settings, 'TRACKER_REGISTRATION_FROM_EMAIL', settings.DEFAULT_FROM_EMAIL
        )

    @property
    def TRACKER_VOLUNTEER_REGISTRATION_FROM_EMAIL(self):
        return getattr(
            settings,
            'TRACKER_VOLUNTEER_REGISTRATION_FROM_EMAIL',
            self.TRACKER_REGISTRATION_FROM_EMAIL,
        )

    @property
    def TRACKER_PUBLIC_SITE_ID(self):
        from django.apps import apps

        if apps.is_installed('django.contrib.sites'):
            return getattr(
                settings, 'TRACKER_PUBLIC_SITE_ID', getattr(settings, 'SITE_ID', None)
            )
        else:
            return None

    # pass everything else through for convenience
    def __getattr__(self, item):
        return getattr(settings, item)


@register
def tracker_settings_checks(app_configs, **kwargs):
    from django.apps import apps

    messages = []
    if hasattr(settings, 'HAS_CELERY'):
        messages.append(
            Warning(
                'HAS_CELERY is deprecated, use TRACKER_HAS_CELERY instead',
                id='tracker.W100',
            )
        )
    if not isinstance(TrackerSettings().TRACKER_HAS_CELERY, bool):
        messages.append(Error('TRACKER_HAS_CELERY should be a bool', id='tracker.E100'))
    if hasattr(settings, 'GIANTBOMB_API_KEY'):
        messages.append(
            Warning(
                'GIANTBOMB_API_KEY is deprecated, use TRACKER_GIANTBOMB_API_KEY instead',
                id='tracker.W101',
            )
        )
    if not isinstance(TrackerSettings().TRACKER_GIANTBOMB_API_KEY, str):
        messages.append(
            Error('TRACKER_GIANTBOMB_API_KEY should be a string', id='tracker.E101')
        )
    # TODO: validate Giant Bomb key?
    if hasattr(settings, 'PRIVACY_POLICY_URL'):
        messages.append(
            Warning(
                'PRIVACY_POLICY_URL is deprecated, use TRACKER_PRIVACY_POLICY_URL instead',
                id='tracker.W102',
            )
        )
    if not isinstance(TrackerSettings().TRACKER_PRIVACY_POLICY_URL, str):
        messages.append(
            Error('TRACKER_PRIVACY_POLICY_URL should be a string', id='tracker.E102')
        )
    if hasattr(settings, 'SWEEPSTAKES_URL'):
        messages.append(
            Warning(
                'SWEEPSTAKES_URL is deprecated, use TRACKER_SWEEPSTAKES_URL instead',
                id='tracker.W103',
            )
        )
    if not isinstance(TrackerSettings().TRACKER_SWEEPSTAKES_URL, str):
        messages.append(
            Error('TRACKER_SWEEPSTAKES_URL should be a string', id='tracker.E103')
        )
    if not isinstance(TrackerSettings().TRACKER_PAGINATION_LIMIT, int):
        messages.append(
            Error('TRACKER_PAGINATION_LIMIT should be an integer', id='tracker.E104')
        )
    if not isinstance(TrackerSettings().TRACKER_LOGO, str):
        messages.append(Error('TRACKER_LOGO should be a string', id='tracker.E105'))
    donate_form = TrackerSettings().TRACKER_DONATE_FORM
    if not isinstance(donate_form, dict):
        messages.append(
            Error('TRACKER_DONATE_FORM should be a dict', id='tracker.E121')
        )
    else:
        for key in donate_form:
            if key not in DEFAULT_DONATE_FORM_CONFIG:
                messages.append(
                    Warning(
                        f'Unknown key `{key}` in TRACKER_DONATE_FORM',
                        id='tracker.W121',
                    )
                )
        presets = donate_form.get('amount_presets')
        if not isinstance(presets, (list, tuple)) or any(
            not isinstance(p, (int, float)) or isinstance(p, bool) or p <= 0
            for p in presets
        ):
            messages.append(
                Error(
                    'TRACKER_DONATE_FORM["amount_presets"] should be a list of positive numbers',
                    id='tracker.E121',
                )
            )
        for key in DEFAULT_DONATE_FORM_CONFIG:
            if key != 'amount_presets' and not isinstance(donate_form.get(key), str):
                messages.append(
                    Error(
                        f'TRACKER_DONATE_FORM[{key!r}] should be a string',
                        id='tracker.E121',
                    )
                )
    # TODO: validate logo URL works?
    if not isinstance(TrackerSettings().TRACKER_ENABLE_BROWSABLE_API, bool):
        messages.append(
            Error('TRACKER_ENABLE_BROWSABLE_API should be a bool', id='tracker.E106')
        )
    if not isinstance(TrackerSettings().PAYPAL_TEST, bool):
        messages.append(Error('PAYPAL_TEST should be a bool', id='tracker.E107'))
    if not hasattr(settings, 'PAYPAL_TEST'):
        messages.append(
            Error(
                'PAYPAL_TEST is completely missing, set it to True for development/testing and False for production mode',
                id='tracker.E108',
            )
        )
    if not isinstance(TrackerSettings().TRACKER_CONTRIBUTORS_URL, str):
        messages.append(
            Error('TRACKER_CONTRIBUTORS_URL should be a string', id='tracker.E109')
        )
    if not isinstance(TrackerSettings().TRACKER_PAYPAL_MAX_DONATE_AGE, int):
        messages.append(
            Error(
                'TRACKER_PAYPAL_MAX_DONATE_AGE should be an integer', id='tracker.E110'
            )
        )
    if not isinstance(TrackerSettings().TRACKER_PAYPAL_SIGNATURE_PREFIX, str):
        messages.append(
            Error(
                'TRACKER_PAYPAL_SIGNATURE_PREFIX should be a string', id='tracker.E111'
            )
        )
    elif not (1 <= len(TrackerSettings().TRACKER_PAYPAL_SIGNATURE_PREFIX) <= 8):
        messages.append(
            Error(
                'TRACKER_PAYPAL_SIGNATURE_PREFIX should be between 1 and 8 characters',
                id='tracker.E111',
            )
        )
    if not isinstance(TrackerSettings().TRACKER_PAYPAL_MAXIMUM_AMOUNT, int):
        messages.append(
            Error(
                'TRACKER_PAYPAL_MAXIMUM_AMOUNT should be an integer', id='tracker.E112'
            )
        )
    if not isinstance(TrackerSettings().TRACKER_REGISTRATION_FROM_EMAIL, str):
        messages.append(
            Error(
                'TRACKER_REGISTRATION_FROM_EMAIL should be a string', id='tracker.E113'
            )
        )
    else:
        try:
            EmailValidator()(TrackerSettings().TRACKER_REGISTRATION_FROM_EMAIL)
        except ValidationError:
            messages.append(
                Error(
                    'TRACKER_REGISTRATION_FROM_EMAIL is not a valid email address',
                    id='tracker.E113',
                )
            )
    if not isinstance(TrackerSettings().TRACKER_VOLUNTEER_REGISTRATION_FROM_EMAIL, str):
        messages.append(
            Error(
                'TRACKER_VOLUNTEER_REGISTRATION_FROM_EMAIL should be a string',
                id='tracker.E114',
            )
        )
    else:
        try:
            EmailValidator()(
                TrackerSettings().TRACKER_VOLUNTEER_REGISTRATION_FROM_EMAIL
            )
        except ValidationError:
            messages.append(
                Error(
                    'TRACKER_VOLUNTEER_REGISTRATION_FROM_EMAIL is not a valid email address',
                    id='tracker.E114',
                )
            )
    if apps.is_installed('django.contrib.sites'):
        site_id = TrackerSettings().TRACKER_PUBLIC_SITE_ID
        if isinstance(site_id, int):
            from django.contrib.sites.models import Site

            try:
                if not Site.objects.filter(id=site_id).exists():
                    messages.append(
                        Error(
                            'Site specified by TRACKER_PUBLIC_SITE_ID/SITE_ID does not exist',
                            id='tracker.E115',
                        )
                    )
            except OperationalError as e:
                messages.append(
                    Error(
                        f'TRACKER_PUBLIC_SITE_ID/SITE_ID is set, but had an error retrieving it\nEnsure that Sites is installed and migrated before you apply this setting\n{e}',
                        id='tracker.E115',
                    )
                )
        else:
            messages.append(
                Error(
                    'TRACKER_PUBLIC_SITE_ID/SITE_ID should be an int', id='tracker.E115'
                )
            )
    elif hasattr(settings, 'TRACKER_PUBLIC_SITE_ID'):
        messages.append(
            Warning(
                'TRACKER_PUBLIC_SITE_ID is set, but will be ignored because the Sites application is not installed.',
                id='tracker.W115',
            )
        )
    if hasattr(settings, 'DOMAIN'):
        messages.append(
            Warning(
                'DOMAIN is set. This is a deprecated setting for the Tracker, but it might have uses on other apps. If this is the case, you may safely silence this warning. See the SILENCED_SYSTEM_CHECKS setting.',
                id='tracker.W116',
            )
        )
    if username := getattr(settings, 'TRACKER_DEFAULT_PRIZE_COORDINATOR', None):
        if not isinstance(username, str):
            messages.append(
                Error(
                    'TRACKER_DEFAULT_PRIZE_COORDINATOR should be a string.',
                    id='tracker.E117',
                )
            )
        else:
            User = get_user_model()

            user = User.objects.filter(**{User.USERNAME_FIELD: username}).first()
            if not user:
                messages.append(
                    Warning(
                        'TRACKER_DEFAULT_PRIZE_COORDINATOR is set, but the username cannot be found. Double check spelling and case sensitivity.',
                        id='tracker.W117',
                    )
                )
    try:
        from django.core.files.storage import storages

        storages['prizes']
    except InvalidStorageError:
        messages.append(
            Info(
                'STORAGES does not have a valid `prizes` configuration, default storage will be used instead.',
                id='tracker.I118',
            )
        )
    return messages
