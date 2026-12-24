import { AmountField } from '../../components/AmountField';
import { useT } from '../../i18n';
import type { AccountKind } from '../../lib/types';
import { canBeOverdrawn, type StandingInput } from './standing';

interface StandingFieldsProps {
  kind: AccountKind;
  value: StandingInput;
  onChange: (value: StandingInput) => void;
  hint?: string;
  required?: boolean;
}

/** Asks in the words of the kind, and for the minus with a check: the number keypad of a phone has none. */
export function StandingFields({ kind, value, onChange, hint, required }: StandingFieldsProps) {
  const w = useT().wealth;
  const label = { giro: w.howMuch, savings: w.howMuch, credit_card: w.onCard, cash: w.howMuchCash, depot: w.worth, loan: w.owed, asset: w.worth }[kind];
  return (
    <>
      <AmountField label={label} value={value.text} hint={hint} required={required} onChange={(text) => onChange({ ...value, text })} />
      {canBeOverdrawn(kind) && (
        <label className="check">
          <input type="checkbox" checked={value.minus} onChange={(event) => onChange({ ...value, minus: event.target.checked })} />
          <span>{w.overdrawn}</span>
        </label>
      )}
    </>
  );
}
