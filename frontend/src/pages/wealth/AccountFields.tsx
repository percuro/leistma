import { useT } from '../../i18n';
import type { AccountKind, Bank } from '../../lib/types';
import { hasBank, hasIban } from './kinds';

export interface AccountValues {
  name: string;
  bank: Bank;
  iban: string;
}

interface AccountFieldsProps {
  kind: AccountKind;
  value: AccountValues;
  onChange: (value: AccountValues) => void;
  /** The end of the IBAN on file: it is never shown whole */
  ibanHint?: string | null;
}

const BANKS: Bank[] = ['dkb', 'n26', 'trade_republic', 'other'];

/** What an account is called, where it is, and its IBAN. */
export function AccountFields({ kind, value, onChange, ibanHint }: AccountFieldsProps) {
  const { wealth: w, money: m, common } = useT();
  return (
    <>
      <label className="field">
        <span>{common.name}</span>
        <input value={value.name} maxLength={80} required autoComplete="off" placeholder={w.namePlaceholder} onChange={(event) => onChange({ ...value, name: event.target.value })} />
      </label>
      {hasBank(kind) && (
        <label className="field">
          <span>{w.bank}</span>
          <select value={value.bank} onChange={(event) => onChange({ ...value, bank: event.target.value as Bank })}>
            {BANKS.map((bank) => <option key={bank} value={bank}>{m.banks[bank]}</option>)}
          </select>
        </label>
      )}
      {hasIban(kind) && (
        <label className="field">
          <span>{w.iban}</span>
          <input value={value.iban} maxLength={42} autoComplete="off" autoCapitalize="characters" spellCheck={false}
            placeholder={ibanHint ? w.ibanKnown(ibanHint) : undefined} onChange={(event) => onChange({ ...value, iban: event.target.value })} />
          <span className="hint">{w.ibanHint}</span>
        </label>
      )}
    </>
  );
}
