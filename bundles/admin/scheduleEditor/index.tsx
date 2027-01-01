import React from 'react';
import { DateTime, IANAZone } from 'luxon';

import { useConstants } from '@common/Constants';
import APIErrorList from '@public/APIErrorList';
import {
  useAdsQuery,
  useEventFromQuery,
  useEventParam,
  useInterviewsQuery,
  usePermission,
  usePrizesQuery,
  useRunsQuery,
  useSplitRuns,
} from '@public/apiv2/hooks';
import { Ad, Interview } from '@public/apiv2/Models';
import Spinner from '@public/spinner';

import LastSlotDropTarget from './dragDrop/lastSlotDropTarget';
import AdRow from './AdRow';
import InterviewRow from './InterviewRow';
import { RunRow } from './RunRow';

function Header({ timezone, title }: { timezone?: string; title?: string }) {
  const { SWEEPSTAKES_URL } = useConstants();
  const sameTimezone = React.useMemo(
    () => !!timezone && IANAZone.isValidZone(timezone) && DateTime.local().zoneName === IANAZone.create(timezone).name,
    [timezone],
  );
  const canViewRuns = usePermission('tracker.view_speedrun');
  const colSpan = canViewRuns ? 9 : 8;
  return (
    <thead>
      {!sameTimezone && (
        <tr>
          <td colSpan={colSpan} className="text-danger">
            Note: All displayed times are in your local timezone, NOT the event timezone!
          </td>
        </tr>
      )}
      <tr>
        <th colSpan={colSpan} style={{ textAlign: 'center' }}>
          {title}
        </th>
      </tr>
      <tr>
        <th>Start Time</th>
        <th>Order</th>
        <th>{SWEEPSTAKES_URL && 'Prizes'}</th>
        <th>Game</th>
        <th>Category</th>
        <th>Runners</th>
        <th>Estimate/Run Time</th>
        <th>Setup</th>
        {canViewRuns && <th>Admin</th>}
      </tr>
    </thead>
  );
}

export default function ScheduleEditor() {
  const { SWEEPSTAKES_URL } = useConstants();
  const eventId = useEventParam();
  const canViewRuns = usePermission('tracker.view_speedrun');
  const canChangeRuns = usePermission('tracker.change_speedrun');
  const canViewInterviews = usePermission('tracker.view_interview');
  const canViewAds = usePermission('tracker.view_ad');
  const canViewPrizes = usePermission('tracker.view_prize');
  const runQueryParams = React.useMemo(() => (canViewRuns ? { all: '' } : {}), [canViewRuns]);
  const interviewQueryParams = React.useMemo(() => (canViewInterviews ? { all: '' } : {}), [canViewInterviews]);

  const {
    data: runs,
    error: runsError,
    isFetching: runsFetching,
    refetch: refetchRuns,
  } = useRunsQuery({ urlParams: eventId, queryParams: runQueryParams });
  const {
    data: interviews,
    error: interviewsError,
    isFetching: interviewsFetching,
    refetch: refetchInterviews,
  } = useInterviewsQuery({ urlParams: eventId, queryParams: interviewQueryParams });
  const {
    data: ads,
    error: adsError,
    isFetching: adsFetching,
    refetch: refetchAds,
  } = useAdsQuery({ urlParams: eventId }, { skip: !canViewAds });
  const {
    data: prizes,
    error: prizesError,
    isFetching: prizesFetching,
    refetch: refetchPrizes,
  } = usePrizesQuery({ urlParams: { eventId, ...(canViewPrizes ? { feed: 'all' } : {}) } }, { skip: !SWEEPSTAKES_URL });
  const {
    data: event,
    error: eventError,
    isFetching: eventFetching,
    refetch: refetchEvent,
  } = useEventFromQuery(eventId);
  const [orderedRuns, unorderedRuns] = useSplitRuns(runs);
  const interstitials = React.useMemo(
    () =>
      orderedRuns.reduce<Record<number, Array<Ad | Interview>>>((interstitials, run, i, runs) => {
        const n = runs.at(i + 1);
        interstitials[run.id] = [...(ads ?? []), ...(interviews ?? [])]
          .filter(i => i.order >= run.order && (n == null || i.order < n.order))
          .sort((a, b) => a.suborder - b.suborder);
        return interstitials;
      }, {}),
    [ads, interviews, orderedRuns],
  );
  const colSpan = canViewRuns ? 9 : 8;
  const lastTargetError = React.useCallback(
    (c: React.ReactNode) => (
      <tr>
        <td colSpan={colSpan}>{c}</td>
      </tr>
    ),
    [colSpan],
  );

  const [showAds, setShowAds] = React.useState(true);
  const [showInterviews, setShowInterviews] = React.useState(true);

  const prizeCount = React.useMemo(() => {
    return prizes?.reduce<Record<number, { start: number; end: number }>>((memo, prize) => {
      if (prize.startrun) {
        memo[prize.startrun] = memo[prize.startrun] || { start: 0, end: 0 };
        memo[prize.startrun].start++;
      }
      if (prize.endrun) {
        memo[prize.endrun] = memo[prize.endrun] || { start: 0, end: 0 };
        memo[prize.endrun].end++;
      }
      return memo;
    }, {});
  }, [prizes]);

  const isFetching = runsFetching || eventFetching || interviewsFetching || adsFetching || prizesFetching;
  const refetch = React.useCallback(() => {
    refetchRuns();
    refetchEvent();
    refetchInterviews();
    if (canViewAds) {
      refetchAds();
    }
    refetchPrizes();
  }, [canViewAds, refetchAds, refetchEvent, refetchInterviews, refetchPrizes, refetchRuns]);
  const refreshInterstitials = React.useCallback(() => {
    refetchInterviews();
    if (canViewAds) {
      refetchAds();
    }
  }, [canViewAds, refetchAds, refetchInterviews]);

  // if the event is a draft, interviews and prize loading may have failed with a 404, bit of a jank way of handling it but easier to test

  const actualInterviewsError = React.useMemo(() => {
    return interviewsError && 'status' in interviewsError && interviewsError.status === 403 && event?.draft
      ? null
      : interviewsError;
  }, [interviewsError, event]);

  const actualPrizesError = React.useMemo(() => {
    return prizesError && 'status' in prizesError && prizesError.status === 403 && event?.draft ? null : prizesError;
  }, [prizesError, event]);

  return (
    <div
      style={{
        display: 'flex',
        flexDirection: 'column',
        height: 'calc(100vh - 190px)', // FIXME: hard coded because of the rest of the layout
        overflow: 'hidden',
      }}>
      <div style={{ display: 'flex', gap: 10, alignItems: 'center' }}>
        <button disabled={isFetching} onClick={refetch}>
          Refresh
        </button>
        {canViewAds && (
          <label>
            <input type="checkbox" checked={showAds} onChange={e => setShowAds(e.target.checked)} />
            Show Ads
          </label>
        )}
        <label>
          <input type="checkbox" checked={showInterviews} onChange={e => setShowInterviews(e.target.checked)} />
          Show Interviews
        </label>
      </div>
      <APIErrorList errors={[runsError, eventError, actualInterviewsError, adsError, actualPrizesError]}>
        <Spinner spinning={isFetching} showPartial={(event && runs) != null}>
          <div style={{ overflow: 'scroll' }}>
            <table className="table table-striped table-condensed small">
              <Header timezone={event?.timezone} title={event?.name} />
              <tbody>
                {orderedRuns.map((r, i, runs) => (
                  <React.Fragment key={r.id}>
                    <RunRow
                      run={r}
                      interstitials={interstitials[r.id].some(i => i.anchor)}
                      prizeCount={prizeCount?.[r.id]}
                      refreshInterstitials={refreshInterstitials}
                    />
                    {interstitials[r.id].map(i =>
                      i.type === 'interview'
                        ? showInterviews && <InterviewRow key={i.id} interview={i} />
                        : showAds && <AdRow key={i.id} ad={i} />,
                    )}
                  </React.Fragment>
                ))}
                {runs?.length ? (
                  canChangeRuns && (
                    <LastSlotDropTarget elementType="tr" displayError={lastTargetError}>
                      <td colSpan={colSpan} style={{ textAlign: 'center' }}>
                        --The End--
                      </td>
                    </LastSlotDropTarget>
                  )
                ) : (
                  <tr>
                    <td colSpan={colSpan} data-testid="empty-event">
                      This event doesn&apos;t have any runs yet. {canChangeRuns && 'Add some!'}
                    </td>
                  </tr>
                )}
                {unorderedRuns.map(r => (
                  <RunRow key={r.id} run={r} refreshInterstitials={refreshInterstitials} />
                ))}
              </tbody>
            </table>
          </div>
        </Spinner>
      </APIErrorList>
    </div>
  );
}
