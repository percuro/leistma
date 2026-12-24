import { Link } from 'react-router-dom';
import { CheckCircleIcon } from '../components/Icons';
import { queryState } from '../components/queryState';
import { Tile } from '../components/Tile';
import { useFormat } from '../hooks/useFormat';
import { useAccounts, useOverview } from '../hooks/useMoney';
import { useSession } from '../hooks/useSession';
import { useT } from '../i18n';

/** The day at a glance. */
export function TodayPage() {
  const { today: d } = useT();
  const format = useFormat();
  const { today } = useSession();
  const accounts = useAccounts();
  const overview = useOverview();
  const open = overview.data?.to_review ?? 0;
  return (
    <>
      <div className="page-head"><h1 data-title={d.title}>{format.long(today)}</h1></div>
      {queryState([accounts, overview], !!accounts.data && !!overview.data) ?? (accounts.data!.accounts.length === 0 ? (
        <div className="group pad">
          <p>{d.start}</p>
          <p className="sub">{d.startText}</p>
          <div><Link className="button primary" to="/wealth?open=new" viewTransition>{d.startAction}</Link></div>
        </div>
      ) : (
        <div className="tiles today">
          <Tile title={d.review} icon={<CheckCircleIcon />} to="/bookings" opens={d.reviewOpens} order={0}>
            {open > 0 ? <><p className="fig"><b>{format.number(open)}</b></p><p className="sub">{d.open(open)}</p></> : <><p className="txt">{d.nothing}</p><p className="sub">{d.allSorted}</p></>}
          </Tile>
        </div>
      ))}
    </>
  );
}
