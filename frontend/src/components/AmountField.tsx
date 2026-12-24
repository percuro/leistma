import { useId, type ReactNode } from 'react';
import { useT } from '../i18n';
import { readCents } from '../lib/money';

interface AmountFieldProps {
  label: string;
  value: string;
  onChange: (text: string) => void;
  hint?: ReactNode;
  required?: boolean;
  placeholder?: string;
}

/** An amount as people type it. What is no amount is said below the field and stops the form. */
export function AmountField({ label, value, onChange, hint, required, placeholder }: AmountFieldProps) {
  const m = useT().money;
  const id = useId();
  const wrong = value.trim() !== '' && readCents(value) === null;
  return (
    <label className="field">
      <span>{label}</span>
      <input
        ref={(input) => input?.setCustomValidity(wrong ? m.amountInvalid : '')}
        inputMode="decimal" autoComplete="off" value={value} placeholder={placeholder} required={required}
        aria-describedby={hint ? id : undefined} onChange={(event) => onChange(event.target.value)}
      />
      {hint && <span className="hint" id={id}>{hint}</span>}
    </label>
  );
}
