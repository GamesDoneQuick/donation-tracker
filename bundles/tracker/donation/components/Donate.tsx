import React from 'react';
import { shallowEqual } from 'react-redux';
import { useLocation } from 'react-router-dom';

import { DefaultDonateFormConfig, useConstants } from '@common/Constants';
import APIErrorList from '@public/APIErrorList';
import { DonationPostBid } from '@public/apiv2/APITypes';
import {
  useBidTreeQuery,
  useDonateMutation,
  useDonatePreflightQuery,
  useEventFromRoute,
  usePrizesQuery,
} from '@public/apiv2/hooks';
import { Event } from '@public/apiv2/Models';
import { RecursiveRecord } from '@public/apiv2/reducers/trackerBaseApi';
import { useCachedCallback } from '@public/hooks/useCachedCallback';
import * as CurrencyUtils from '@public/util/currency';
import { useEventCurrency } from '@public/util/currency';
import { hasItems } from '@public/util/Types';
import Anchor from '@uikit/Anchor';
import Button from '@uikit/Button';
import Checkbox from '@uikit/Checkbox';
import Container from '@uikit/Container';
import CurrencyInput from '@uikit/CurrencyInput';
import ErrorAlert from '@uikit/ErrorAlert';
import Header from '@uikit/Header';
import LoadingDots from '@uikit/LoadingDots';
import Markdown from '@uikit/Markdown';
import Text from '@uikit/Text';
import TextInput from '@uikit/TextInput';

import validateDonation, { DonationFormEntry } from '@tracker/donation/validateDonation';

import { AnalyticsEvent, track } from '../../analytics/Analytics';
import DonationIncentives from './DonationIncentives';
import DonationPrizes from './DonationPrizes';

import styles from './Donate.mod.css';

function formatDonateText(template: string, vars: Record<string, string>) {
  return template.replace(/\{(\w+)\}/g, (match, key) => (key in vars ? vars[key] : match));
}

function Internal({ event }: { event: Event }) {
  const { PRIVACY_POLICY_URL, SWEEPSTAKES_URL, PAYPAL_MAXIMUM_AMOUNT } = useConstants();
  const { data: prizes, ...prizesState } = usePrizesQuery(
    { urlParams: { eventId: event.id, feed: 'current' } },
    { pollingInterval: 300000 },
  );
  const { data: bids, ...bidsState } = useBidTreeQuery({ urlParams: { eventId: event.id, feed: 'open' } });
  const [donation, setDonation] = React.useState<DonationFormEntry>({
    requested_email: '',
    requested_alias: '',
    comment: '',
    bids: [],
    email_optin: false,
    domain: 'PAYPAL',
  });
  const [donate, donateState] = useDonateMutation();
  const reset = React.useCallback(() => donateState.reset(), [donateState]);

  const { DONATE_FORM } = useConstants();
  const formConfig = React.useMemo(() => ({ ...DefaultDonateFormConfig, ...DONATE_FORM }), [DONATE_FORM]);
  const eventCurrency = useEventCurrency();
  const templateVars = React.useMemo(
    () => ({
      receiver_name: event.receivername,
      receiver_short: event.receiver_short,
      event_name: event.name,
      minimum_donation: eventCurrency(event.minimumdonation),
      maximum_donation: eventCurrency(event.maximum_paypal_donation ?? PAYPAL_MAXIMUM_AMOUNT),
      privacy_policy_url: PRIVACY_POLICY_URL,
    }),
    [
      PAYPAL_MAXIMUM_AMOUNT,
      PRIVACY_POLICY_URL,
      event.maximum_paypal_donation,
      event.minimumdonation,
      event.name,
      event.receiver_short,
      event.receivername,
      eventCurrency,
    ],
  );
  const formatText = React.useCallback((template: string) => formatDonateText(template, templateVars), [templateVars]);

  const urlHash = useLocation().hash;
  React.useEffect(() => {
    const presetAmount = CurrencyUtils.parseCurrency(urlHash);
    if (presetAmount != null) {
      setDonation(donation => (donation.amount == null ? { ...donation, amount: presetAmount } : donation));
    }
  }, [urlHash]);

  const tracked = React.useRef(false);

  React.useEffect(() => {
    if (prizes && bids && !tracked.current) {
      track(AnalyticsEvent.DONATE_FORM_VIEWED, {
        event_url_id: event.id,
        prize_count: prizes.length,
        bid_count: bids.length,
      });
      tracked.current = true;
    }
  }, [bids, event, prizes]);

  const errors = validateDonation(event, donation, PAYPAL_MAXIMUM_AMOUNT);

  const allErrors = React.useMemo(() => {
    let allErrors: RecursiveRecord | null = null;
    if (errors?.status === 400) {
      allErrors = errors.data as RecursiveRecord;
    }
    return allErrors;
  }, [errors]);

  const [confirmUrl, setConfirmUrl] = React.useState('');
  const confirmRef = React.useRef<HTMLFormElement | null>(null);
  React.useEffect(() => {
    if (confirmUrl && confirmRef.current) {
      confirmRef.current.submit();
    }
  }, [confirmUrl]);

  const [error, setError] = React.useState<string | null>(null);

  if (error) {
    // thrown here so that it tears down the entire tree to make it obvious something is very wrong
    throw new Error(error);
  }

  const handleSubmit = React.useCallback(async () => {
    if (errors == null && donation.amount) {
      const { data } = await donate({ ...donation, amount: donation.amount, event: event.id });
      if (data?.confirm_url) {
        const url = new URL(data.confirm_url, window.location.origin);
        if (url.origin === window.location.origin) {
          setConfirmUrl(url.toString());
        } else {
          // this is a serious misconfiguration issue
          setError(
            `confirmation url and window url origin did not match, server configuration is incorrect\nExpected: ${window.location.origin}\nActual: ${url.origin}`,
          );
        }
      } else {
        bidsState.refetch();
      }
    }
  }, [errors, donation, donate, event.id, bidsState]);

  const updateName = React.useCallback(
    (name: string) => setDonation(donation => ({ ...donation, requested_alias: name })),
    [],
  );
  const updateEmail = React.useCallback(
    (email: string) => setDonation(donation => ({ ...donation, requested_email: email })),
    [],
  );
  const toggleWantsEmails = React.useCallback(
    () => setDonation(donation => ({ ...donation, email_optin: !donation.email_optin })),
    [],
  );
  const updateAmount = React.useCallback((amount: number) => {
    setDonation(donation => ({ ...donation, amount }));
  }, []);
  const updateAmountPreset = useCachedCallback(amount => setDonation(donation => ({ ...donation, amount })), []);
  const updateComment = React.useCallback((comment: string) => setDonation(donation => ({ ...donation, comment })), []);
  const addBid = React.useCallback(
    (bid: DonationPostBid) =>
      setDonation(donation => ({
        ...donation,
        bids: [...donation.bids, bid],
      })),
    [],
  );
  const deleteBid = React.useCallback(
    (bid: DonationPostBid) =>
      setDonation(donation => ({
        ...donation,
        bids: donation.bids.filter(b => !shallowEqual(b, bid)),
      })),
    [],
  );

  if (!event.allow_donations) {
    return (
      <Container>
        <Header>{event.name} is not currently accepting donations.</Header>
      </Container>
    );
  }

  return (
    <Container>
      {<form style={{ display: 'none' }} ref={confirmRef} action={confirmUrl} method="post" />}
      {formConfig.title && (
        <Header size={Header.Sizes.H1} marginless>
          <Markdown inline>{formatText(formConfig.title)}</Markdown>
        </Header>
      )}
      {formConfig.subtitle && (
        <Text size={Text.Sizes.SIZE_16}>
          <Markdown inline>{formatText(formConfig.subtitle)}</Markdown>
        </Text>
      )}
      <section className={styles.section}>
        <ErrorAlert errors={allErrors?.comment} />
        <TextInput
          name="alias"
          value={donation.requested_alias}
          label={formConfig.alias_label ? <Markdown inline>{formatText(formConfig.alias_label)}</Markdown> : undefined}
          hint={formConfig.alias_hint ? <Markdown inline>{formatText(formConfig.alias_hint)}</Markdown> : undefined}
          size={TextInput.Sizes.LARGE}
          onChange={updateName}
          maxLength={32}
          autoFocus
        />
        <ErrorAlert errors={allErrors?.email} />
        <TextInput
          name="email"
          value={donation.requested_email}
          label="Email Address"
          hint={
            PRIVACY_POLICY_URL && (
              <>
                Click <Anchor href={PRIVACY_POLICY_URL}>here</Anchor> for our privacy policy
              </>
            )
          }
          size={TextInput.Sizes.LARGE}
          type={TextInput.Types.EMAIL}
          onChange={updateEmail}
          maxLength={128}
        />

        <Checkbox
          checked={donation.email_optin}
          onChange={toggleWantsEmails}
          label={
            <Text size={Text.Sizes.SIZE_14}>
              {event.receiver_solicitation_text || `Check here to receive emails from ${event.receivername}`}
            </Text>
          }>
          {event.receiver_privacy_policy && (
            <Text size={Text.Sizes.SIZE_12}>
              Click <Anchor href={event.receiver_privacy_policy}>here</Anchor> for the privacy policy for{' '}
              {event.receivername}
            </Text>
          )}
        </Checkbox>

        <ErrorAlert errors={donation.amount != null ? allErrors?.amount : null} />

        <CurrencyInput
          name="amount"
          value={donation.amount}
          label="Amount"
          currency={event?.paypalcurrency}
          hint={formConfig.amount_hint ? <Markdown inline>{formatText(formConfig.amount_hint)}</Markdown> : undefined}
          size={CurrencyInput.Sizes.LARGE}
          onChange={updateAmount}
          step={0.01}
          min={event.minimumdonation}
          max={event.maximum_paypal_donation ?? PAYPAL_MAXIMUM_AMOUNT}
        />
        <div className={styles.amountPresets}>
          {formConfig.amount_presets.map(amountPreset => (
            <Button
              className={styles.amountPreset}
              key={amountPreset}
              look={Button.Looks.OUTLINED}
              onClick={updateAmountPreset(amountPreset)}>
              {eventCurrency(amountPreset)}
            </Button>
          ))}
        </div>

        <ErrorAlert errors={allErrors?.comment} />

        <TextInput
          name="comment"
          value={donation.comment}
          label={
            formConfig.comment_label ? <Markdown inline>{formatText(formConfig.comment_label)}</Markdown> : undefined
          }
          placeholder="Enter Comment Here"
          hint={formConfig.comment_hint ? <Markdown inline>{formatText(formConfig.comment_hint)}</Markdown> : undefined}
          multiline
          onChange={updateComment}
          maxLength={5000}
          rows={5}
        />
      </section>
      {prizesState.isLoading ? (
        <LoadingDots />
      ) : (
        hasItems(prizes) &&
        SWEEPSTAKES_URL && (
          <section className={styles.section}>
            <DonationPrizes prizes={prizes} />
          </section>
        )
      )}
      {bidsState.isLoading ? (
        <LoadingDots />
      ) : (
        hasItems(bids) && (
          <section className={styles.section}>
            <ErrorAlert errors={allErrors?.bids} />
            <Header size={Header.Sizes.H3}>Incentives</Header>
            {formConfig.incentives_intro && (
              <Text>
                <Markdown inline>{formatText(formConfig.incentives_intro)}</Markdown>
              </Text>
            )}
            {formConfig.incentives_disclaimer && (
              <Text className={styles.disclaimer} size={Text.Sizes.SIZE_12} color={Text.Colors.MUTED}>
                <Markdown inline>{formatText(formConfig.incentives_disclaimer)}</Markdown>
              </Text>
            )}
            <DonationIncentives
              className={styles.incentives}
              donation={donation}
              bids={bids}
              addBid={addBid}
              deleteBid={deleteBid}
            />
          </section>
        )
      )}
      <section className={styles.section}>
        {formConfig.submit_header && (
          <Header size={Header.Sizes.H3}>
            <Markdown inline>{formatText(formConfig.submit_header)}</Markdown>
          </Header>
        )}
        <ErrorAlert errors={allErrors} />
        <APIErrorList errors={donateState.error} reset={reset} />
        {formConfig.submit_disclaimer && (
          <Text className={styles.disclaimer} size={Text.Sizes.SIZE_12} color={Text.Colors.MUTED}>
            <Markdown inline>{formatText(formConfig.submit_disclaimer)}</Markdown>
          </Text>
        )}
        <Button
          size={Button.Sizes.LARGE}
          disabled={errors != null || donateState.isLoading}
          fullwidth
          onClick={handleSubmit}
          data-testid="donation-submit">
          Donate {eventCurrency(donation.amount ?? 0)}
        </Button>
      </section>
      {event.receiver_logo && (
        <section className={styles.section}>
          <img style={{ width: '100%' }} alt={event.receivername} src={event.receiver_logo} />
        </section>
      )}
    </Container>
  );
}

export default function Donate() {
  useDonatePreflightQuery();
  const { data } = useEventFromRoute();

  return data ? <Internal event={data} /> : <LoadingDots />;
}
