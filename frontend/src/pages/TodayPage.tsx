import { lazy, Suspense } from 'react';
import { loadChunk } from '../app/lazy';
import { CheckCircleIcon, ShieldIcon } from '../components/Icons';
import { FileIcon } from '../components/MoneyIcons';
import { queryState } from '../components/queryState';
import { SettingRow } from '../components/SettingRow';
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
import { oldBalance } from './today/free-lines';
import { Steps } from './today/Steps';
import { stepsDone } from './today/ready';

// Opened now and then; the page itself is what everybody waits for
const sheets = () => loadChunk(() => import('./today/sheets'));
const FreeSheet = lazy(() => sheets().then((m) => ({ default: m.FreeSheet })));
const EmergencySheet = lazy(() => sheets().then((m) => ({ default: m.EmergencySheet })));
const SeenSheet = lazy(() => sheets().then((m) => ({ default: m.SeenSheet })));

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
      {queryState([accounts, overview, outlook], !!accounts.data && !!overview.data && !!outlook.data) ?? (
        <Glance outlook={outlook.data!} accounts={accounts.data!.accounts} shared={accounts.data!.members.length > 1} questions={overview.data!.to_review} />
      )}
    </>
  );
}

function Glance({ outlook, accounts, shared, questions }: { outlook: Outlook; accounts: MoneyAccount[]; shared: boolean; questions: number }) {
  const { today: d } = useT();
  const format = useFormat();
  const [open, show] = useOpenSheet();
  const { free, curve, emergency } = outlook;
  const { amount_cents: saved } = emergency;
  const ready = stepsDone(outlook).every(Boolean);
  const old = oldBalance(outlook);
  // Beside each other when there are two, as wide as the page when one is alone
  const alone = saved === null || questions === 0 ? 'full' : undefined;
  const close = () => show(null);
  return (
    <>
      {free && <FreeCard outlook={{ ...outlook, free }} onOpen={() => show('free')} />}
      {old && <OldBalance {...old} account={accounts.find(({ id }) => id === old.account_id)} />}
      {!ready && <Steps outlook={outlook} accounts={accounts} shared={shared} onOpen={show} />}
      <div className="tiles today">
        {curve.length > 1 && <CurveTile outlook={outlook} order={0} />}
        {saved !== null && <EmergencyTile emergency={{ ...emergency, amount_cents: saved }} order={1} className={alone} onOpen={() => show('emergency')} />}
        {questions > 0 && (
          <Tile title={d.review} icon={<CheckCircleIcon />} to="/bookings" opens={d.reviewOpens} order={2} className={alone}>
            <div><p className="fig"><b>{format.number(questions)}</b></p><p className="sub">{d.open(questions)}</p></div>
          </Tile>
        )}
      </div>
      <Decisions outlook={outlook} />
      <ComingList outlook={outlook} />
      {ready && saved === null && <ul className="group"><SettingRow icon={<ShieldIcon />} title={d.emergency} value={d.noEmergencyText} onOpen={() => show('emergency')} /></ul>}
      <Suspense>
        {open === 'free' && <FreeSheet outlook={outlook} accounts={accounts} onClose={close} />}
        {open === 'emergency' && <EmergencySheet outlook={outlook} accounts={accounts} onClose={close} />}
        {open === 'seen' && <SeenSheet onClose={close} />}
      </Suspense>
    </>
  );
}

/** The number is only as good as the balance it starts from. */
function OldBalance({ account_id: id, known_on: day, account }: { account_id: number; known_on: string; account?: MoneyAccount }) {
  const { today: d } = useT();
  const format = useFormat();
  // Who reads in files does that again; who typed the balance in looks it up again
  const files = !!account?.last_booking_on;
  return (
    <ul className="group">
      <SettingRow icon={<FileIcon />} title={d.oldBalance(format.dayMonth(day))} value={files ? d.newFile : d.newBalance} to={files ? `/bookings?open=file&account=${id}` : `/wealth?open=account-${id}`} />
    </ul>
  );
}
