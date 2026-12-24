import { lazy, Suspense } from 'react';
import { Link } from 'react-router-dom';
import { loadChunk } from '../app/lazy';
import { CheckCircleIcon } from '../components/Icons';
import { queryState } from '../components/queryState';
import { Tile } from '../components/Tile';
import { useFormat } from '../hooks/useFormat';
import { useAccounts, useOutlook, useOverview } from '../hooks/useMoney';
import { useOpenSheet } from '../hooks/useOpenSheet';
import { useSession } from '../hooks/useSession';
import { useT } from '../i18n';
import type { MoneyAccount, Outlook } from '../lib/types';
import { ComingList, Decisions } from './today/ComingList';
import { CurveTile } from './today/CurveTile';
import { EmergencyTile } from './today/EmergencyTile';
import { FreeCard } from './today/FreeCard';

// Opened now and then; the page itself is what everybody waits for
const sheets = () => loadChunk(() => import('./today/sheets'));
const FreeSheet = lazy(() => sheets().then((m) => ({ default: m.FreeSheet })));
const EmergencySheet = lazy(() => sheets().then((m) => ({ default: m.EmergencySheet })));

/** The day at a glance: what is free until payday, what is still to come, and what wants an answer. */
export function TodayPage() {
  const { today: d } = useT();
  const format = useFormat();
  const { today } = useSession();
  const accounts = useAccounts();
  const overview = useOverview();
  const outlook = useOutlook();
  return (
    <>
      <div className="page-head"><h1 data-title={d.title}>{format.long(today)}</h1></div>
      {queryState([accounts, overview, outlook], !!accounts.data && !!overview.data && !!outlook.data) ?? (accounts.data!.accounts.length === 0 ? (
        <div className="group pad">
          <p>{d.start}</p>
          <p className="sub">{d.startText}</p>
          <div><Link className="button primary" to="/wealth?open=new" viewTransition>{d.startAction}</Link></div>
        </div>
      ) : (
        <Glance outlook={outlook.data!} accounts={accounts.data!.accounts} questions={overview.data!.to_review} />
      ))}
    </>
  );
}

function Glance({ outlook, accounts, questions }: { outlook: Outlook; accounts: MoneyAccount[]; questions: number }) {
  const { today: d } = useT();
  const format = useFormat();
  const [open, show] = useOpenSheet();
  const { free, curve } = outlook;
  const close = () => show(null);
  return (
    <>
      {outlook.contracts === 0 && outlook.suggestions > 0 && (
        <div className="group pad">
          <p>{d.found(outlook.suggestions)}</p>
          <p className="sub">{d.foundText}</p>
          <div><Link className="button primary" to="/fixed?open=suggestions" viewTransition>{d.look}</Link></div>
        </div>
      )}
      {free ? <FreeCard outlook={{ ...outlook, free }} onOpen={() => show('free')} /> : (
        <div className="group pad">
          <p>{d.noStanding}</p>
          <p className="sub">{d.noStandingText}</p>
          <div><Link className="button" to="/wealth" viewTransition>{d.noStandingAction}</Link></div>
        </div>
      )}
      <div className="tiles today">
        {curve.length > 1 && <CurveTile outlook={outlook} order={0} />}
        <EmergencyTile outlook={outlook} order={1} onOpen={() => show('emergency')} />
        <Tile title={d.review} icon={<CheckCircleIcon />} to="/bookings" opens={d.reviewOpens} order={2}>
          {questions > 0 ? <div><p className="fig"><b>{format.number(questions)}</b></p><p className="sub">{d.open(questions)}</p></div> : <div><p className="txt">{d.nothing}</p><p className="sub">{d.allSorted}</p></div>}
        </Tile>
      </div>
      <Decisions outlook={outlook} />
      <ComingList outlook={outlook} />
      <Suspense>
        {open === 'free' && <FreeSheet outlook={outlook} accounts={accounts} onClose={close} />}
        {open === 'emergency' && <EmergencySheet outlook={outlook} accounts={accounts} onClose={close} />}
      </Suspense>
    </>
  );
}
