import { useId, type ReactNode } from 'react';
import { useFeedback } from '../../components/feedback-context';
import { useT } from '../../i18n';
import { errorText } from '../../lib/api';

interface WholeFieldProps {
  label: string;
  value: string;
  min: number;
  max: number;
  hint?: ReactNode;
  required?: boolean;
  onChange: (text: string) => void;
}

/** An age, a year, a number of months. */
export function WholeField({ label, value, min, max, hint, required, onChange }: WholeFieldProps) {
  const id = useId();
  return (
    <label className="field">
      <span>{label}</span>
      <input type="number" inputMode="numeric" min={min} max={max} step={1} value={value} required={required} aria-describedby={hint ? id : undefined} onChange={(event) => onChange(event.target.value)} />
      {hint && <span className="hint" id={id}>{hint}</span>}
    </label>
  );
}

/** The end of every form here: what went wrong, and the way out. */
export function FormEnd({ change, onCancel }: { change: { isPending: boolean; error: Error | null }; onCancel?: () => void }) {
  const { common } = useT();
  return (
    <>
      {change.error && <p className="error m-0" role="alert">{errorText(change.error)}</p>}
      <div className="button-row">
        <button type="submit" className="button primary" disabled={change.isPending}>{common.save}</button>
        {onCancel && <button type="button" className="button quiet" onClick={onCancel}>{common.cancel}</button>}
      </div>
    </>
  );
}

interface EntryActionsProps {
  /** Asked before it is deleted */
  question: string;
  removeLabel: string;
  change: { isPending: boolean; error: Error | null };
  onEdit: () => void;
  onRemove: () => void;
  children?: ReactNode;
}

/** What can be done with an entry, at the end of its sheet. */
export function EntryActions({ question, removeLabel, change, onEdit, onRemove, children }: EntryActionsProps) {
  const p = useT().pension;
  const { confirm } = useFeedback();
  const ask = async () => {
    if (await confirm(question, { confirmLabel: removeLabel, danger: true })) onRemove();
  };
  return (
    <div className="aside">
      {change.error && <p className="error" role="alert">{errorText(change.error)}</p>}
      <div className="button-row">
        {children}
        <button type="button" className="button" onClick={onEdit}>{p.edit}</button>
        <button type="button" className="button danger" disabled={change.isPending} onClick={() => void ask()}>{removeLabel}</button>
      </div>
    </div>
  );
}
