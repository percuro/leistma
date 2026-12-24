import { useState, type FormEvent } from 'react';
import { AmountField } from '../../components/AmountField';
import { useFeedback } from '../../components/feedback-context';
import { Sheet } from '../../components/Sheet';
import { removeEntry, usePensionChange, writeEntry } from '../../hooks/usePension';
import { useSession } from '../../hooks/useSession';
import { useI18n, useT } from '../../i18n';
import type { Pension, Scenario, ScenarioKind, ScenarioValues } from '../../lib/types';
import { newScenario, SCENARIO_KINDS, scenarioDraft, scenarioValues, type ScenarioDraft } from './drafts';
import { EntryActions, FormEnd, WholeField } from './fields';
import { useScenarioWords } from './scenario-words';

/** What changes for each age if this happens, and whether everything else counts it in. */
export function ScenarioSheet({ scenario, onClose }: { scenario: Scenario; onClose: () => void }) {
  const { pension: p, common } = useT();
  const { lang } = useI18n();
  const { toast } = useFeedback();
  const words = useScenarioWords();
  const [edits, setEdits] = useState(false);
  const count = usePensionChange((active: boolean) => writeEntry('scenarios', scenario.id, { ...scenarioValues(scenarioDraft(scenario, lang)), is_active: active }), (pension) => {
    toast(pension.scenarios.find((one) => one.id === scenario.id)?.is_active ? p.countedNow : p.uncounted);
  });
  const remove = usePensionChange(() => removeEntry('scenarios', scenario.id), () => {
    onClose();
    toast(common.deleted);
  });
  const name = p.scenarios[scenario.kind];
  if (edits) {
    return (
      <Sheet name={name} title={p.newScenarioTitle} onClose={onClose}>
        <ScenarioForm id={scenario.id} start={scenarioDraft(scenario, lang)} onDone={() => setEdits(false)} onCancel={() => setEdits(false)} />
      </Sheet>
    );
  }
  return (
    <Sheet name={name} title={p.scenarioTitle} text={words.describe(scenario)} onClose={onClose}>
      {scenario.is_over ? <p>{p.overText}</p> : scenario.effects.length > 0 && (
        <section>
          <p className="sub">{p.scenarioText}</p>
          <dl className="facts">
            {scenario.effects.map(({ age, low_cents: low, high_cents: high }) => {
              const [bad, good] = [words.signed(low), words.signed(high)];
              return <div key={age}><dt>{p.effectAt(String(age))}</dt><dd>{bad === good ? bad : p.effectBetween(bad, good)}</dd></div>;
            })}
          </dl>
          <p className="sub">{p.effectHint}{scenario.relief_cents > 0 && ` ${p.effectHouse}`}</p>
        </section>
      )}
      {!scenario.is_over && (
        <label className="check">
          <input type="checkbox" checked={count.isPending ? count.variables : scenario.is_active} disabled={count.isPending} onChange={(event) => count.mutate(event.target.checked)} />
          <span>{p.count}<span className="hint">{p.countHint}</span></span>
        </label>
      )}
      <EntryActions question={p.confirmRemoveScenario} removeLabel={p.remove} change={remove.error ? remove : { isPending: remove.isPending, error: count.error }} onEdit={() => setEdits(true)} onRemove={() => remove.mutate()} />
    </Sheet>
  );
}

interface NewScenarioProps {
  /** Null: still to be chosen */
  kind: ScenarioKind | null;
  /** The new one, with what it changes */
  onAdded: (id: number) => void;
  onClose: () => void;
}

export function NewScenarioSheet({ kind, onAdded, onClose }: NewScenarioProps) {
  const p = useT().pension;
  const { today } = useSession();
  const start = newScenario(kind ?? 'part_time', Number(today.slice(0, 4)) + 1);
  return (
    <Sheet name={kind ? p.scenarios[kind] : p.whatIf} title={p.newScenarioTitle} onClose={onClose}>
      <ScenarioForm id={null} start={start} onDone={(pension) => onAdded(Math.max(...pension.scenarios.map(({ id }) => id)))} onCancel={onClose} />
    </Sheet>
  );
}

interface ScenarioFormProps {
  id: number | null;
  start: ScenarioDraft;
  onDone: (pension: Pension) => void;
  onCancel: () => void;
}

function ScenarioForm({ id, start, onDone, onCancel }: ScenarioFormProps) {
  const p = useT().pension;
  const { today } = useSession();
  const [draft, setDraft] = useState(start);
  const set = (values: Partial<ScenarioDraft>) => setDraft({ ...draft, ...values });
  const save = usePensionChange((values: ScenarioValues) => writeEntry('scenarios', id, values), onDone);
  const submit = (event: FormEvent) => {
    event.preventDefault();
    const values = scenarioValues(draft);
    if (values) save.mutate(values);
  };
  const { kind } = draft;
  const isHouse = kind === 'house';
  const year = Number(today.slice(0, 4));
  return (
    <form className="form" onSubmit={submit}>
      <label className="field">
        <span>{p.scenarioKind}</span>
        <select value={kind} onChange={(event) => set({ kind: event.target.value as ScenarioKind })}>
          {SCENARIO_KINDS.map((one) => <option key={one} value={one}>{p.scenarios[one]}</option>)}
        </select>
      </label>
      <div className={isHouse ? undefined : 'grid-2'}>
        <WholeField label={isHouse ? p.houseYear : p.fromYear} value={draft.from} min={Math.min(year, Number(start.from))} max={year + 60} required onChange={(from) => set({ from })} />
        {!isHouse && <WholeField label={p.months} value={draft.months} min={1} max={240} required onChange={(months) => set({ months })} />}
      </div>
      {kind === 'part_time' && <WholeField label={p.incomePercent} value={draft.income} min={0} max={100} required onChange={(income) => set({ income })} />}
      {kind === 'parental_leave' && (
        <label className="check">
          <input type="checkbox" checked={draft.credited} onChange={(event) => set({ credited: event.target.checked })} />
          <span>{p.credited}<span className="hint">{p.creditedHint}</span></span>
        </label>
      )}
      {isHouse && (
        <>
          <AmountField label={p.equity} value={draft.equity} onChange={(equity) => set({ equity })} hint={p.equityHint} />
          <AmountField label={p.relief} value={draft.relief} onChange={(relief) => set({ relief })} hint={p.reliefHint} />
        </>
      )}
      <AmountField label={isHouse ? p.savesLessHouse : p.savesLess} value={draft.less} onChange={(less) => set({ less })} hint={p.savesLessHint} />
      <FormEnd change={save} onCancel={onCancel} />
    </form>
  );
}
