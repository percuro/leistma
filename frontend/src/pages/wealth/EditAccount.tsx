import { useState, type FormEvent } from 'react';
import { useFeedback } from '../../components/feedback-context';
import { Sheet } from '../../components/Sheet';
import { useAccountDetail, useMoneyChange } from '../../hooks/useMoney';
import { useT } from '../../i18n';
import { apiFetch, errorText } from '../../lib/api';
import type { Member, MoneyAccount } from '../../lib/types';
import { AccountFields, type AccountValues } from './AccountFields';

interface EditAccountProps {
  account: MoneyAccount;
  members: Member[];
  /** Back to the account */
  onDone: () => void;
  onClose: () => void;
}

/** What only its owner may do: rename it, hand it over, close it, delete it. */
export function EditAccount({ account, members, onDone, onClose }: EditAccountProps) {
  const t = useT();
  const w = t.wealth;
  const { confirm, toast } = useFeedback();
  const detail = useAccountDetail(account.id, true);
  const [values, setValues] = useState<AccountValues>({ name: account.name, bank: account.bank, iban: '' });
  const [owner, setOwner] = useState('');
  const path = `/v1/accounts/${account.id}`;
  const update = (body: object) => apiFetch<MoneyAccount>(path, { method: 'PATCH', body: JSON.stringify(body) });
  const save = useMoneyChange(() => update({ name: values.name, bank: values.bank, ...(values.iban.trim() && { iban: values.iban }) }), () => {
    toast(t.common.saved);
    onDone();
  });
  const handOver = useMoneyChange(() => update({ owner_id: Number(owner) }), () => {
    toast(w.handedOver);
    onDone();
  });
  const archive = useMoneyChange((archived: boolean) => update({ archived }), (_, archived) => {
    toast(archived ? w.archived : w.unarchived);
    onClose();
  });
  const forget = useMoneyChange(() => apiFetch<void>(`${path}/csv-mapping`, { method: 'DELETE' }), () => toast(w.columnsForgotten));
  const remove = useMoneyChange(() => apiFetch<void>(path, { method: 'DELETE' }), () => {
    toast(w.removed);
    onClose();
  });
  const others = members.filter((member) => member.id !== account.owner_id);
  const askHandOver = async (event: FormEvent) => {
    event.preventDefault();
    const name = others.find((member) => member.id === Number(owner))?.name;
    if (name && await confirm(w.confirmHandOver(name), { confirmLabel: w.handOver })) handOver.mutate();
  };
  const askRemove = async () => {
    if (await confirm(w.confirmRemove(account.name), { confirmLabel: w.remove, danger: true })) remove.mutate();
  };
  const submit = (event: FormEvent) => {
    event.preventDefault();
    save.mutate();
  };
  const failed = [archive, forget, remove].find((change) => change.isError);
  return (
    <Sheet name={account.name} title={w.editTitle} onClose={onDone}>
      <form className="form" onSubmit={submit}>
        <AccountFields kind={account.kind} value={values} onChange={setValues} ibanHint={account.iban_hint} />
        {save.isError && <p className="error m-0" role="alert">{errorText(save.error)}</p>}
        <div className="button-row">
          <button type="submit" className="button primary" disabled={save.isPending}>{t.common.save}</button>
          <button type="button" className="button quiet" onClick={onDone}>{t.common.cancel}</button>
        </div>
      </form>
      {account.visibility === 'shared' && others.length > 0 && (
        <form className="aside form" onSubmit={(event) => void askHandOver(event)}>
          <h3>{w.owner}</h3>
          <label className="field">
            <span>{w.handOver}</span>
            <select value={owner} required onChange={(event) => setOwner(event.target.value)}>
              <option value="">{t.files.pickColumn}</option>
              {others.map((member) => <option key={member.id} value={member.id}>{member.name}</option>)}
            </select>
            <span className="hint">{w.ownerHint}</span>
          </label>
          {handOver.isError && <p className="error m-0" role="alert">{errorText(handOver.error)}</p>}
          <button type="submit" className="button" disabled={!owner || handOver.isPending}>{w.handOver}</button>
        </form>
      )}
      <div className="aside form">
        {detail.data?.csv_mapping && <button type="button" className="button" disabled={forget.isPending} onClick={() => forget.mutate()}>{w.forgetColumns}</button>}
        {!account.archived && <p className="hint m-0">{w.archiveHint}</p>}
        <div className="button-row">
          <button type="button" className="button" disabled={archive.isPending} onClick={() => archive.mutate(!account.archived)}>{account.archived ? w.unarchive : w.archive}</button>
          <button type="button" className="button danger" disabled={remove.isPending} onClick={() => void askRemove()}>{w.remove}</button>
        </div>
        {failed && <p className="error m-0" role="alert">{errorText(failed.error)}</p>}
      </div>
    </Sheet>
  );
}
