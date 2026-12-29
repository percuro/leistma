import type { ReactNode } from 'react';
import { Link } from 'react-router-dom';
import { CheckIcon } from '../../components/Icons';
import { EyeIcon } from '../../components/MoneyIcons';
import { SettingRow } from '../../components/SettingRow';
import { useT } from '../../i18n';
import type { MoneyAccount, Outlook } from '../../lib/types';
import { stepsDone } from './ready';

interface StepsProps {
  outlook: Outlook;
  accounts: MoneyAccount[];
  /** Somebody else lives here: what do they get to see? */
  shared: boolean;
  onOpen: (sheet: string) => void;
}

/** What is still missing until the number is right. Only the next step has its words and its action. */
export function Steps({ outlook, accounts, shared, onOpen }: StepsProps) {
  const { today: d, wealth: w, bookings: b } = useT();
  const done = stepsDone(outlook);
  const next = done.indexOf(false);
  const unknown = outlook.accounts.find((account) => account.amount_cents === null)?.account_id;
  const others = accounts.some((account) => !account.archived && account.reads_bookings && account.has_bookings);
  const found = outlook.suggestions;
  const steps: { title: string; text: string; actions: ReactNode }[] = [
    {
      title: d.stepAccount,
      text: d.stepAccountText,
      actions: (
        <>
          <Link className="button primary" to="/wealth?open=new" viewTransition>{d.stepAccountAction}</Link>
          {others && <button type="button" className="button" onClick={() => onOpen('free')}>{d.stepAccountOther}</button>}
        </>
      ),
    },
    {
      title: d.stepBalance,
      text: d.stepBalanceText,
      actions: (
        <>
          <Link className="button primary" to={`/wealth?open=account-${unknown}`} viewTransition>{w.addBalance}</Link>
          <Link className="button" to={`/bookings?open=file&account=${unknown}`} viewTransition>{b.readFile}</Link>
        </>
      ),
    },
    {
      title: d.stepFixed,
      text: found > 0 ? `${d.found(found)} ${d.foundText}` : d.stepFixedText,
      actions: found > 0
        ? <Link className="button primary" to="/fixed?open=suggestions" viewTransition>{d.look}</Link>
        : <Link className="button primary" to="/fixed?open=new" viewTransition>{d.stepFixedAction}</Link>,
    },
  ];
  return (
    <section aria-labelledby="steps">
      <h2 className="label" id="steps">{d.steps(done.filter((one) => !one).length)}</h2>
      <ol className="group">
        {steps.map(({ title, text, actions }, index) => (
          <li key={title} className="row wrap" aria-current={index === next ? 'step' : undefined}>
            <span className="row-icon" aria-hidden="true">{done[index] ? <CheckIcon /> : <b>{index + 1}</b>}</span>
            <span className="main">
              <span className="title">{title}</span>
              {done[index] && <span className="meta">{d.stepDone}</span>}
              {index === next && <span className="meta">{text}</span>}
            </span>
            {index === next && <span className="step-actions">{actions}</span>}
          </li>
        ))}
      </ol>
      {shared && <ul className="group"><SettingRow icon={<EyeIcon />} title={d.seen} value={d.seenShort} onOpen={() => onOpen('seen')} /></ul>}
    </section>
  );
}
