import { useState } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import { ChevronLeftIcon } from '../components/Icons';
import { queryState } from '../components/queryState';
import { useOpenSheet } from '../hooks/useOpenSheet';
import { usePension } from '../hooks/usePension';
import { useSession } from '../hooks/useSession';
import { useT } from '../i18n';
import type { Pension, PensionMine } from '../lib/types';
import { Assumed, Mine, Scenarios, Start } from './pension/Basis';
import { SCENARIO_KINDS } from './pension/drafts';
import { LetterSheet } from './pension/LetterSheet';
import { AssumptionsSheet, NeedSheet, SavingsSheet, ShareSheet, YouSheet } from './pension/ProfileSheets';
import { ProvisionSheet } from './pension/ProvisionSheet';
import { Reach, Sources } from './pension/Reach';
import { NewScenarioSheet, ScenarioSheet } from './pension/ScenarioSheet';

/** Will it be enough in old age: for oneself, and for whoever shares theirs. */
export function PensionPage() {
  const t = useT();
  const p = t.pension;
  const { id: me } = useSession();
  const navigate = useNavigate();
  const asked = Number(new URLSearchParams(useLocation().search).get('person')) || me;
  const own = usePension(me);
  const people = own.data?.people ?? [];
  const chosen = !own.data || people.some((person) => person.id === asked) ? asked : me;
  const shown = usePension(chosen);
  const [open, show] = useOpenSheet();
  const waiting = queryState([own, shown], !!own.data && !!shown.data);
  const pension = shown.data;
  return (
    <>
      <Link className="back" to="/wealth" viewTransition><ChevronLeftIcon />{t.nav.wealth}</Link>
      <div className="page-head"><h1>{t.nav.pension}</h1></div>
      {people.length > 1 && (
        <div className="chips person-chips" role="group" aria-label={p.person}>
          {people.map(({ id, name }) => (
            <button key={id} type="button" className="chip" aria-pressed={id === chosen} onClick={() => void navigate(id === me ? '/pension' : `/pension?person=${id}`, { replace: true })}>{name}</button>
          ))}
        </div>
      )}
      {waiting ?? <Projection key={chosen} pension={pension!} name={people.find((person) => person.id === chosen)?.name ?? ''} onOpen={pension!.mine ? show : undefined} />}
      {!waiting && pension!.mine && open && <Sheets open={open} pension={pension!} mine={pension!.mine} show={show} />}
    </>
  );
}

const USUAL_AGE = 67;

function Projection({ pension, name, onOpen }: { pension: Pension; name: string; onOpen?: (sheet: string) => void }) {
  const p = useT().pension;
  const { ages, mine, missing, rules, scenarios } = pension;
  const [picked, setPicked] = useState<number | null>(null);
  const at = (age: number | null) => ages.find((one) => one.age === age);
  const chosen = at(picked) ?? at(pension.wish_age) ?? at(USUAL_AGE) ?? ages[0];
  if (!pension.is_shown) return <div className="group pad"><p>{p.hidden(name)}</p><p className="sub">{p.hiddenText}</p></div>;
  return (
    <div className="settings">
      <div>
        {chosen ? (
          <>
            <Reach pension={pension} chosen={chosen} onChoose={setPicked} onNeed={onOpen && (() => onOpen('need'))} />
            <Sources pension={pension} chosen={chosen} />
          </>
        ) : onOpen ? <Start missing={missing} onOpen={onOpen} /> : <div className="group pad"><p>{p.notYet(name)}</p></div>}
      </div>
      <div>
        <Scenarios scenarios={scenarios} chosen={chosen} onOpen={onOpen} />
        {mine && <Mine mine={mine} onOpen={onOpen!} />}
        <Assumed pension={pension} shared={pension.people.length > 1} onOpen={onOpen} />
        <p className="sub">{p.disclaimer(String(rules.year))}{!rules.is_current && ` ${p.outdated}`}</p>
      </div>
    </div>
  );
}

interface SheetsProps {
  open: string;
  pension: Pension;
  mine: PensionMine;
  show: (sheet: string | null) => void;
}

/** The sheet that stands in the address, if there is such a thing. */
function Sheets({ open, pension, mine, show }: SheetsProps) {
  const close = () => show(null);
  const [what, which] = open.split('-');
  const { profile } = mine;
  if (what === 'letter') return <LetterSheet mine={mine} onClose={close} />;
  if (what === 'need') return <NeedSheet profile={profile} onClose={close} />;
  if (what === 'you') return <YouSheet profile={profile} onClose={close} />;
  if (what === 'savings') return <SavingsSheet profile={profile} onClose={close} />;
  if (what === 'share') return <ShareSheet profile={profile} onClose={close} />;
  if (what === 'assumptions' && pension.assumptions) return <AssumptionsSheet pension={pension} onClose={close} />;
  if (what === 'provision') {
    const provision = mine.provisions.find(({ id }) => id === Number(which));
    return provision || which === 'new' ? <ProvisionSheet key={which} provision={provision} onClose={close} /> : null;
  }
  if (what !== 'scenario') return null;
  const scenario = pension.scenarios.find(({ id }) => id === Number(which));
  if (scenario) return <ScenarioSheet key={which} scenario={scenario} onClose={close} />;
  const kind = SCENARIO_KINDS.find((one) => one === which) ?? null;
  return kind || which === 'new' ? <NewScenarioSheet key={which} kind={kind} onAdded={(id) => show(`scenario-${id}`)} onClose={close} /> : null;
}
