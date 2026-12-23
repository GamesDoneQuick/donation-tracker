import React from 'react';

export interface DonateFormConfig {
  amount_presets: number[];
  title: string;
  subtitle: string;
  alias_label: string;
  alias_hint: string;
  amount_hint: string;
  comment_label: string;
  comment_hint: string;
  incentives_intro: string;
  incentives_disclaimer: string;
  submit_header: string;
  submit_disclaimer: string;
}

export const DefaultDonateFormConfig: DonateFormConfig = {
  amount_presets: [25, 50, 75, 100, 250, 500],
  title: 'Thank You For Your Donation',
  subtitle: '100% of your donation goes directly to {receiver_name}.',
  alias_label: 'Preferred Name/Alias',
  alias_hint: 'Leave blank to donate anonymously',
  amount_hint: 'Minimum donation is **{minimum_donation}**  \nMaximum donation is **{maximum_donation}**',
  comment_label: 'Leave a Comment?',
  comment_hint:
    'Please refrain from offensive language or hurtful remarks. All donation comments are screened and will be removed from the website if deemed unacceptable.',
  incentives_intro:
    'Donation incentives can be used to add bonus runs to the schedule and influence choices by runners. Would you like to put your donation towards an incentive?',
  incentives_disclaimer: '',
  submit_header: 'Donate!',
  submit_disclaimer: '',
};

export const DefaultConstants = {
  PRIVACY_POLICY_URL: '',
  SWEEPSTAKES_URL: '',
  DONATE_FORM: DefaultDonateFormConfig,
  ANALYTICS_URL: '',
  APIV2_ROOT: '',
  ADMIN_ROOT: '',
  STATIC_URL: '/static/',
  PAGINATION_LIMIT: 0,
  PAYPAL_MAXIMUM_AMOUNT: 0,
  ROOT_PATH: '',
};

const Constants = React.createContext(DefaultConstants);

export function useConstants() {
  return React.useContext(Constants);
}

export default Constants;
