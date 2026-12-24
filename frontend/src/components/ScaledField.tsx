import { useId, type ReactNode } from 'react';
import { readScaled } from '../lib/numbers';

interface ScaledFieldProps {
  label: string;
  value: string;
  /** How many whole parts one is counted in: 100 for percents */
  scale: number;
  /** In those parts */
  max: number;
  /** What to say if it is no such number */
  wrong: string;
  hint?: ReactNode;
  required?: boolean;
  onChange: (text: string) => void;
}

/** A number with decimals as people type it, with a comma or a point. */
export function ScaledField({ label, value, scale, max, wrong, hint, required, onChange }: ScaledFieldProps) {
  const id = useId();
  const read = readScaled(value, scale);
  const bad = value.trim() !== '' && (read === null || read > max);
  return (
    <label className="field">
      <span>{label}</span>
      <input ref={(input) => input?.setCustomValidity(bad ? wrong : '')} inputMode="decimal" autoComplete="off" value={value} required={required}
        aria-describedby={hint ? id : undefined} onChange={(event) => onChange(event.target.value)} />
      {hint && <span className="hint" id={id}>{hint}</span>}
    </label>
  );
}
