import { useState, type FormEvent } from 'react';
import { AmountField } from '../../components/AmountField';
import { useFeedback } from '../../components/feedback-context';
import { TrashIcon } from '../../components/Icons';
import { ScaledField } from '../../components/ScaledField';
import { Sheet } from '../../components/Sheet';
import { useFormat } from '../../hooks/useFormat';
import { removeEntry, usePensionChange, writeLetter } from '../../hooks/usePension';
import { useSession } from '../../hooks/useSession';
import { useI18n, useT } from '../../i18n';
import { errorText } from '../../lib/api';
import { POINT, readScaled, writeScaled } from '../../lib/numbers';
import type { PensionMine, PensionStatement } from '../../lib/types';
import { orNull, written } from './drafts';
import { EntryActions, FormEnd } from './fields';

/** Above this the two ways of working it out do not fit together any more */
const FITS_PERCENT = 5;
const MOST_POINTS = 150 * POINT;

/** The yearly letter of the pension insurance: the points everything else builds on. */
export function LetterSheet({ mine, onClose }: { mine: PensionMine; onClose: () => void }) {
  const { pension: p, common } = useT();
  const { lang } = useI18n();
  const format = useFormat();
  const { toast } = useFeedback();
  const [latest, ...earlier] = mine.statements;
  const [mode, setMode] = useState<'view' | 'edit' | 'new'>('view');
  const remove = usePensionChange((id: number) => removeEntry('statements', id), () => toast(common.deleted));
  if (!latest || mode !== 'view') {
    return (
      <Sheet name={p.letter} title={p.letterTitle} text={p.letterText} fields onClose={onClose}>
        <LetterForm before={mode === 'edit' ? latest : undefined} income={latest?.income_cents} onDone={latest ? () => setMode('view') : onClose} />
      </Sheet>
    );
  }
  const facts = [
    [p.points, writeScaled(latest.points, POINT, lang)],
    [p.gross, format.amount(latest.income_cents)],
  ];
  return (
    <Sheet name={p.letter} title={p.letterOf(writeScaled(latest.points, POINT, lang), format.date(latest.stated_on))} onClose={onClose}>
      <dl className="facts">{facts.map(([name, value]) => <div key={name}><dt>{name}</dt><dd>{value}</dd></div>)}</dl>
      <Check compared={mine.compared} />
      {earlier.length > 0 && (
        <details className="aside">
          <summary>{p.earlier(earlier.length)}</summary>
          <ul className="group">
            {earlier.map((letter) => (
              <li key={letter.id}>
                <div className="row">
                  <span className="main">{p.letterOf(writeScaled(letter.points, POINT, lang), format.date(letter.stated_on))}</span>
                  <button type="button" className="icon-button" aria-label={p.removeLetter(format.date(letter.stated_on))} disabled={remove.isPending} onClick={() => remove.mutate(letter.id)}><TrashIcon /></button>
                </div>
              </li>
            ))}
          </ul>
          {remove.isError && <p className="error" role="alert">{errorText(remove.error)}</p>}
        </details>
      )}
      <EntryActions question={p.confirmRemoveLetter(format.date(latest.stated_on))} removeLabel={p.remove} change={remove} onEdit={() => setMode('edit')} onRemove={() => remove.mutate(latest.id)}>
        <button type="button" className="button primary" onClick={() => setMode('new')}>{p.newLetter}</button>
      </EntryActions>
    </Sheet>
  );
}

/** What the letter promises beside the same thing worked out here: a slip in the points shows at once. */
function Check({ compared }: Pick<PensionMine, 'compared'>) {
  const p = useT().pension;
  const format = useFormat();
  if (!compared) return null;
  const { promised_cents: promised, worked_out_cents: here, age_months: months } = compared;
  const off = promised > 0 ? Math.round((100 * Math.abs(here - promised)) / promised) : 0;
  const age = p.atAge(Math.floor(months / 12), months % 12);
  return (
    <section className="aside">
      <h3>{p.check}</h3>
      <dl className="facts">
        <div><dt>{p.checkPromised}</dt><dd>{format.euros(promised)}</dd></div>
        <div><dt>{p.checkHere}</dt><dd>{format.euros(here)}</dd></div>
      </dl>
      <p className="sub">{off <= FITS_PERCENT ? p.checkFits(age) : p.checkOff(age, format.number(off))}</p>
    </section>
  );
}

interface LetterFormProps {
  /** The one to correct */
  before?: PensionStatement;
  /** Of the last letter: mostly it is still about right */
  income?: number;
  onDone: () => void;
}

function LetterForm({ before, income: last, onDone }: LetterFormProps) {
  const { pension: p } = useT();
  const { lang } = useI18n();
  const { toast } = useFeedback();
  const { today } = useSession();
  const [day, setDay] = useState(before?.stated_on ?? `${Number(today.slice(0, 4)) - 1}-12-31`);
  const [points, setPoints] = useState(before ? writeScaled(before.points, POINT, lang) : '');
  const [income, setIncome] = useState(written(before?.income_cents ?? last ?? null, lang));
  const [promised, setPromised] = useState(written(before?.promised_cents ?? null, lang));
  const save = usePensionChange(async (values: Omit<PensionStatement, 'id'>) => {
    const pension = await writeLetter(values);
    // Another day is another letter for the server
    return before && before.stated_on !== values.stated_on ? removeEntry('statements', before.id) : pension;
  }, () => {
    toast(p.letterSaved);
    onDone();
  });
  const submit = (event: FormEvent) => {
    event.preventDefault();
    const [counted, gross, sum] = [readScaled(points, POINT), orNull(income), orNull(promised)];
    if (counted === null || gross === undefined || sum === undefined) return;
    save.mutate({ stated_on: day, points: counted, income_cents: gross ?? 0, promised_cents: sum });
  };
  return (
    <form className="form" onSubmit={submit}>
      <label className="field">
        <span>{p.letterDay}</span>
        <input type="date" value={day} max={today} required onChange={(event) => setDay(event.target.value)} />
        <span className="hint">{p.letterDayHint}</span>
      </label>
      <ScaledField label={p.points} value={points} scale={POINT} max={MOST_POINTS} wrong={p.pointsWrong} hint={p.pointsHint} required onChange={setPoints} />
      <AmountField label={p.income} value={income} onChange={setIncome} hint={p.incomeHint} required />
      <AmountField label={p.promised} value={promised} onChange={setPromised} hint={p.promisedHint} />
      <FormEnd change={save} onCancel={onDone} />
    </form>
  );
}
