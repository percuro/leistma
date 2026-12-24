import type { ReactNode } from 'react';
import { BasketIcon, BookIcon, ChartIcon, CheckIcon, ClockIcon, PlusIcon, ShieldIcon, UserIcon, UsersIcon } from '../../components/Icons';
import { ChildIcon, CoinsIcon, EyeIcon, FileIcon, HouseIcon, SunsetIcon, WalletIcon } from '../../components/MoneyIcons';
import { SettingGroup } from '../../components/SettingRow';
import { useFormat } from '../../hooks/useFormat';
import { useI18n, useT } from '../../i18n';
import { PERCENT, POINT, writeScaled } from '../../lib/numbers';
import type { Pension, PensionAge, PensionMine, Provision, ProvisionKind, Scenario, ScenarioKind } from '../../lib/types';
import { SCENARIO_KINDS } from './drafts';
import { Line } from './Line';
import { useScenarioWords } from './scenario-words';

export type Open = (sheet: string) => void;

const SCENARIO_ICONS: Record<ScenarioKind, ReactNode> = { part_time: <ClockIcon />, parental_leave: <ChildIcon />, house: <HouseIcon /> };
const PROVISION_ICONS: Record<ProvisionKind, ReactNode> = {
  company: <UsersIcon />, civil_service: <UsersIcon />, riester: <ShieldIcon />, savings_plan: <ShieldIcon />, basis: <ShieldIcon />, private: <FileIcon />, other: <FileIcon />,
};

/** Changes somebody thinks about, and what each would make of the chosen age. */
export function Scenarios({ scenarios, chosen, onOpen }: { scenarios: Scenario[]; chosen: PensionAge | undefined; onOpen?: Open }) {
  const p = useT().pension;
  const words = useScenarioWords();
  const open = onOpen && chosen ? SCENARIO_KINDS.filter((kind) => !scenarios.some((scenario) => scenario.kind === kind)) : [];
  if (scenarios.length + open.length === 0) return null;
  const add = onOpen && scenarios.length > 0 && <button type="button" className="button small quiet" onClick={() => onOpen('scenario-new')}><PlusIcon />{p.addScenario}</button>;
  return (
    <SettingGroup title={p.whatIf} action={add}>
      {scenarios.map((scenario) => (
        <Line key={scenario.id} icon={SCENARIO_ICONS[scenario.kind]} title={p.scenarios[scenario.kind]} onOpen={onOpen && (() => onOpen(`scenario-${scenario.id}`))}
          value={[words.describe(scenario), scenario.is_active && !scenario.is_over && p.counted].filter(Boolean).join(' · ')}
          badge={<span className="amt">{scenario.is_over ? p.over : words.effect(scenario, chosen?.age)}</span>} />
      ))}
      {open.map((kind) => (
        <Line key={kind} icon={SCENARIO_ICONS[kind]} title={p.scenarios[kind]} value={p.scenarioTexts[kind]} badge={<span className="sub">{p.tryIt}</span>} onOpen={() => onOpen!(`scenario-${kind}`)} />
      ))}
    </SettingGroup>
  );
}

/** What one has oneself: the letter, the contracts, the savings. */
export function Mine({ mine, onOpen }: { mine: PensionMine; onOpen: Open }) {
  const p = useT().pension;
  const { lang } = useI18n();
  const format = useFormat();
  const { statements: [letter], provisions, profile } = mine;
  /** An amount a month as it is, a balance with what is added to it: the two must not look alike */
  const described = ({ name, kind, from_age: from, amount_cents: amount, monthly_cents: added }: Provision) => {
    const often = amount !== null ? p.aMonth : p.savedToday;
    const what = name === p.kinds[kind] ? '' : `${p.kinds[kind]}, `;
    return `${what}${p.startsAt(String(from))}, ${added > 0 && amount === null ? p.savingsMore(format.euros(added)) : often}`;
  };
  const saved = profile.savings_cents > 0 || profile.saving_cents > 0;
  return (
    <SettingGroup title={p.mine} action={<button type="button" className="button small quiet" onClick={() => onOpen('provision-new')}><PlusIcon />{p.addContract}</button>}>
      <Line icon={<BookIcon />} title={p.letter} value={letter ? p.letterOf(writeScaled(letter.points, POINT, lang), format.date(letter.stated_on)) : p.letterMissing} onOpen={() => onOpen('letter')} />
      {provisions.map((provision) => (
        <Line key={provision.id} icon={PROVISION_ICONS[provision.kind]} title={provision.name} value={described(provision)}
          badge={<span className="amt">{format.euros(provision.amount_cents ?? provision.capital_cents)}</span>} onOpen={() => onOpen(`provision-${provision.id}`)} />
      ))}
      <Line icon={<CoinsIcon />} title={p.savings} value={saved || profile.accounts.length > 0 ? profile.saving_cents > 0 && p.savingsMore(format.euros(profile.saving_cents)) : p.savingsNone}
        badge={saved && <span className="amt">{format.euros(profile.savings_cents)}</span>} onOpen={() => onOpen('savings')} />
    </SettingGroup>
  );
}

/** What everything is worked out with. Somebody else sees it without a way to change it. */
export function Assumed({ pension, shared, onOpen }: { pension: Pension; shared: boolean; onOpen?: Open }) {
  const p = useT().pension;
  const { lang } = useI18n();
  const format = useFormat();
  const { assumptions, mine, need_cents: need, wish_age: wish } = pension;
  const to = (sheet: string) => onOpen && (() => onOpen(sheet));
  const rate = (bp: number) => writeScaled(bp, PERCENT, lang);
  const amt = (text: string) => <span className="amt">{text}</span>;
  return (
    <SettingGroup title={p.basis}>
      {(onOpen || need !== null) && (
        <Line icon={<WalletIcon />} title={p.need} value={[need === null && p.needNone, wish !== null && p.needWish(String(wish))].filter(Boolean).join(', ')} badge={need !== null && amt(format.euros(need))} onOpen={to('need')} />
      )}
      {mine && <Line icon={<UserIcon />} title={p.you} value={mine.profile.born_on ? p.bornOn(format.longDate(mine.profile.born_on)) : p.youNone} onOpen={to('you')} />}
      {assumptions && (
        <>
          <Line icon={<ChartIcon />} title={p.returns} value={p.returnsText} badge={amt(p.returnsRange(rate(assumptions.return_low_bp), rate(assumptions.return_high_bp)))} onOpen={to('assumptions')} />
          <Line icon={<BasketIcon />} title={p.prices} value={p.pricesText} badge={amt(p.pricesRate(rate(assumptions.prices_bp)))} onOpen={to('assumptions')} />
          <Line icon={<SunsetIcon />} title={p.lasting} value={p.lastingText} badge={amt(String(assumptions.last_age))} onOpen={to('assumptions')} />
        </>
      )}
      {mine && shared && <Line icon={<EyeIcon />} title={p.who} value={mine.profile.is_shared ? p.whoAll : p.whoOnly} onOpen={to('share')} />}
    </SettingGroup>
  );
}

/** Two things nothing works without. */
export function Start({ missing, onOpen }: { missing: Pension['missing']; onOpen: Open }) {
  const p = useT().pension;
  const line = (what: 'birthday' | 'statement', icon: ReactNode, title: string, text: string, sheet: string) =>
    missing.includes(what) ? <Line icon={icon} title={title} value={text} onOpen={() => onOpen(sheet)} /> : <Line icon={<CheckIcon />} title={title} value={p.there} onOpen={() => onOpen(sheet)} />;
  if (missing.includes('years')) return <div className="group pad"><p>{p.pastWork}</p></div>;
  return (
    <section className="tile full reach-tile">
      <div className="tile-head"><SunsetIcon /><span>{p.start}</span></div>
      <p>{p.startText}</p>
      <ul className="group">
        {line('birthday', <UserIcon />, p.startBirthday, p.startBirthdayText, 'you')}
        {line('statement', <BookIcon />, p.startLetter, p.startLetterText, 'letter')}
      </ul>
    </section>
  );
}

