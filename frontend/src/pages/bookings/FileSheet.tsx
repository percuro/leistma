import { useState, type FormEvent } from 'react';
import { useSearchParams } from 'react-router-dom';
import { Sheet } from '../../components/Sheet';
import { useMoneyChange } from '../../hooks/useMoney';
import { useT } from '../../i18n';
import { apiFetch, errorText } from '../../lib/api';
import type { CsvColumns, CsvMapping, FileImport, ImportAnswer } from '../../lib/types';
import type { AccountsProps } from './account-names';
import { AccountSelect } from './AccountSelect';
import { ImportFacts } from './Imports';

/** The kinds as well as the endings: phones offer nothing to pick otherwise. */
const KINDS = '.csv,.xml,.txt,text/csv,text/plain,text/xml,application/xml';

const send = (account: number, file: File) =>
  apiFetch<ImportAnswer>(`/v1/accounts/${account}/imports?${new URLSearchParams({ file_name: file.name })}`, {
    method: 'POST', body: file, headers: { 'Content-Type': 'application/octet-stream' },
  });

/** A file from the bank: pick it, if need be say what its columns mean, then see what it brought. */
export function FileSheet({ accounts, onClose }: AccountsProps & { onClose: () => void }) {
  const t = useT();
  const f = t.files;
  const [params] = useSearchParams();
  const active = accounts.filter((account) => !account.archived);
  const fromBanks = active.filter((account) => account.kind !== 'cash');
  const choices = fromBanks.length > 0 ? fromBanks : active;
  const [account, setAccount] = useState(() => (choices.find(({ id }) => id === Number(params.get('account'))) ?? choices[0])?.id ?? 0);
  const [file, setFile] = useState<File | null>(null);
  const [columns, setColumns] = useState<CsvColumns | null>(null);
  const [done, setDone] = useState<FileImport | null>(null);
  const read = useMoneyChange(async (mapping: CsvMapping | null) => {
    if (mapping) await apiFetch(`/v1/accounts/${account}/csv-mapping`, { method: 'PUT', body: JSON.stringify(mapping) });
    return send(account, file!);
  }, (answer) => {
    setColumns(answer.columns);
    setDone(answer.done);
  });
  const bank = choices.find(({ id }) => id === account)?.bank ?? 'other';
  const submit = (event: FormEvent) => {
    event.preventDefault();
    if (file) read.mutate(null);
  };
  const again = () => {
    setDone(null);
    setFile(null);
    read.reset();
  };

  if (done) {
    return (
      <Sheet key="done" name={t.bookings.readFile} title={f.result(done.new)} text={done.file_name} onClose={onClose}>
        <ImportFacts id={done.id} />
        <div className="button-row">
          <button type="button" className="button primary" onClick={onClose}>{t.common.done}</button>
          <button type="button" className="button" onClick={again}>{f.another}</button>
        </div>
      </Sheet>
    );
  }
  const error = read.isError && <p className="error m-0" role="alert">{errorText(read.error)}</p>;
  if (columns) {
    return (
      <Sheet key="columns" name={t.bookings.readFile} title={f.columnsTitle} text={f.columnsIntro} fields onClose={onClose}>
        <ColumnsForm columns={columns} busy={read.isPending} error={error} onSave={(mapping) => read.mutate(mapping)} onBack={() => setColumns(null)} />
      </Sheet>
    );
  }
  return (
    <Sheet key="file" name={t.bookings.readFile} title={f.title} text={f.intro} onClose={onClose}>
      <form className="form" onSubmit={submit}>
        <AccountSelect accounts={choices} value={account} onChange={setAccount} />
        <label className="field">
          <span>{f.file}</span>
          <input type="file" accept={KINDS} required onChange={(event) => {
            setFile(event.target.files?.[0] ?? null);
            read.reset();
          }} />
          <span className="hint">{f.where[bank]}</span>
        </label>
        {error}
        <button type="submit" className="button primary wide" disabled={!file || read.isPending}>{read.isPending ? f.reading : f.read}</button>
      </form>
    </Sheet>
  );
}

const FIELDS = ['booked_on', 'amount', 'counterparty', 'purpose', 'counterparty_iban'] as const;
const NEEDED = new Set<string>(['booked_on', 'amount']);

interface ColumnsFormProps {
  columns: CsvColumns;
  busy: boolean;
  error: React.ReactNode;
  onSave: (mapping: CsvMapping) => void;
  onBack: () => void;
}

/** One select per meaning, with a value from the file below it: that shows at once whether it fits. */
function ColumnsForm({ columns: { columns, samples, guess }, busy, error, onSave, onBack }: ColumnsFormProps) {
  const t = useT();
  const f = t.files;
  const [chosen, setChosen] = useState<Record<string, string>>(() => Object.fromEntries(FIELDS.map((field) => [field, guess[field] ?? ''])));
  const [decimal, setDecimal] = useState<',' | '.'>(guess.decimal === '.' ? '.' : ',');
  const example = (name: string) => {
    const index = columns.indexOf(name);
    return index < 0 ? '' : (samples.map((line) => line[index]).find(Boolean) ?? '');
  };
  const submit = (event: FormEvent) => {
    event.preventDefault();
    onSave({
      booked_on: chosen.booked_on, amount: chosen.amount, decimal,
      counterparty: chosen.counterparty || null, purpose: chosen.purpose || null, counterparty_iban: chosen.counterparty_iban || null,
    });
  };
  return (
    <form className="form" onSubmit={submit}>
      {FIELDS.map((field) => (
        <label key={field} className="field">
          <span>{f.column[field]}</span>
          <select value={chosen[field]} required={NEEDED.has(field)} onChange={(event) => setChosen({ ...chosen, [field]: event.target.value })}>
            <option value="">{NEEDED.has(field) ? f.pickColumn : f.noColumn}</option>
            {columns.map((column, index) => <option key={`${index}-${column}`} value={column}>{column}</option>)}
          </select>
          {example(chosen[field]) && <span className="hint words">{f.example(example(chosen[field]))}</span>}
        </label>
      ))}
      <fieldset className="plain">
        <legend>{f.decimal}</legend>
        <div className="chips">
          <button type="button" className="chip" aria-pressed={decimal === ','} onClick={() => setDecimal(',')}>{f.comma}</button>
          <button type="button" className="chip" aria-pressed={decimal === '.'} onClick={() => setDecimal('.')}>{f.point}</button>
        </div>
      </fieldset>
      {error}
      <div className="button-row">
        <button type="submit" className="button primary" disabled={busy}>{busy ? f.reading : f.read}</button>
        <button type="button" className="button quiet" onClick={onBack}>{t.common.cancel}</button>
      </div>
    </form>
  );
}
