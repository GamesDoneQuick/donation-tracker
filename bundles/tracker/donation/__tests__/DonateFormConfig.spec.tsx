import React from 'react';
import MockAdapter from 'axios-mock-adapter';
import { Provider } from 'react-redux';
import { Route, Routes } from 'react-router-dom';
import { StaticRouter } from 'react-router-dom/server';
import { render } from '@testing-library/react';

import Constants, { DefaultConstants, DefaultDonateFormConfig } from '@common/Constants';
import Endpoints from '@public/apiv2/Endpoints';
import HTTPUtils from '@public/apiv2/HTTPUtils';
import { setRoot } from '@public/apiv2/reducers/apiRoot';
import { trackerApi } from '@public/apiv2/reducers/trackerApi';
import { store } from '@public/apiv2/Store';

import { getFixtureMixedBidsTree } from '@spec/fixtures/bid';
import { getFixturePagedEvent } from '@spec/fixtures/event';
import { waitForSpinner } from '@spec/helpers/rtl';

import Donate from '../components/Donate';

describe('Donate form config', () => {
  const eventId = 2;
  let mock: MockAdapter;

  beforeAll(() => {
    mock = new MockAdapter(HTTPUtils.getInstance(), { onNoMatch: 'throwException' });
  });

  beforeEach(() => {
    store.dispatch(setRoot({ root: '//testserver/', limit: 500, csrfToken: 'deadbeef' }));
    store.dispatch(trackerApi.util.resetApiState());
    mock.reset();
    mock.onGet('//testserver/' + Endpoints.EVENTS).reply(() => [200, getFixturePagedEvent({ id: eventId })]);
    mock
      .onGet('//testserver/' + Endpoints.BIDS({ eventId, feed: 'open', tree: true }))
      .reply(() => [200, getFixtureMixedBidsTree()]);
  });

  afterAll(() => {
    mock.restore();
  });

  it('renders custom presets, templated text, disclaimers, and hides blank optional fields', async () => {
    const rendered = render(
      <Constants.Provider
        value={{
          ...DefaultConstants,
          PAYPAL_MAXIMUM_AMOUNT: 1000,
          DONATE_FORM: {
            ...DefaultDonateFormConfig,
            amount_presets: [5, 25, 100, 250],
            title: 'Donate to {receiver_name}',
            subtitle: 'Your donation goes directly to the charity.',
            alias_label: 'Your Name/Alias',
            amount_hint: 'Minimum donation is **{minimum_donation}**',
            comment_label: 'Leave a Comment',
            comment_hint: '',
            incentives_intro: 'Affect the event with your donation by selecting an incentive!',
            incentives_disclaimer: 'Incentives are non-binding.',
            submit_header: '',
            submit_disclaimer: 'See our [Privacy Policy](https://example.com/legal/).',
          },
        }}>
        <Provider store={store}>
          <StaticRouter location={`/donate/${eventId}`}>
            <Routes>
              <Route path="/donate/:eventId" element={<Donate />} />
            </Routes>
          </StaticRouter>
        </Provider>
      </Constants.Provider>,
    );

    await waitForSpinner(rendered);
    await rendered.findByLabelText('Your Name/Alias');
    await waitForSpinner(rendered);

    const { queryByText, queryByRole, getByText, getByRole, getByLabelText } = rendered;

    expect(getByText('Donate to Receiver')).not.toBeNull();
    expect(getByText('Your donation goes directly to the charity.')).not.toBeNull();
    expect(getByLabelText('Your Name/Alias')).not.toBeNull();
    expect(getByText(/Minimum donation is/)).not.toBeNull();
    expect(queryByText(/Maximum donation is/)).toBeNull();
    expect(getByRole('button', { name: '$5.00' })).not.toBeNull();
    expect(queryByRole('button', { name: '$500.00' })).toBeNull();
    expect(getByLabelText('Leave a Comment')).not.toBeNull();
    expect(queryByText(/offensive language/i)).toBeNull();
    expect(getByText('Affect the event with your donation by selecting an incentive!')).not.toBeNull();
    expect(getByText('Incentives are non-binding.')).not.toBeNull();
    expect(queryByRole('heading', { name: 'Donate!' })).toBeNull();
    const privacyLink = getByRole('link', { name: 'Privacy Policy' }) as HTMLAnchorElement;
    expect(privacyLink.href).toBe('https://example.com/legal/');
  });
});
