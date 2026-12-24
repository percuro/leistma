import { useState, type FormEvent } from 'react';
import { CategorySelect } from '../../components/CategoryChoice';
import { useFeedback } from '../../components/feedback-context';
import { TrashIcon } from '../../components/Icons';
import { queryState } from '../../components/queryState';
import { Sheet } from '../../components/Sheet';
import { useCategories, useMoneyChange, useRules } from '../../hooks/useMoney';
import { useT } from '../../i18n';
import { apiFetch, errorText } from '../../lib/api';
import type { SortingRule } from '../../lib/types';

/** "If the name contains … then it is …", for what learning alone does not get right. */
export function RulesSheet({ onClose }: { onClose: () => void }) {
  const r = useT().rules;
  const rules = useRules();
  const { categories } = useCategories();
  const { confirm } = useFeedback();
  const remove = useMoneyChange((id: number) => apiFetch<void>(`/v1/rules/${id}`, { method: 'DELETE' }));
  const ask = async (rule: SortingRule) => {
    if (await confirm(r.confirmRemove(rule.words), { confirmLabel: r.remove(rule.words), danger: true })) remove.mutate(rule.id);
  };
  return (
    <Sheet name={r.title} title={r.sheetTitle} text={r.intro} onClose={onClose}>
      {queryState([rules], !!rules.data) ?? (rules.data!.length === 0 ? <p className="subtle">{r.none}</p> : (
        <ul className="list">
          {rules.data!.map((rule) => (
            <li key={rule.id} className="row">
              <span className="main">
                <span className="title">{rule.words}</span>
                <span className="meta">{categories.nameOf(rule.category)}</span>
              </span>
              <span className="badge">{rule.shared ? r.forAll : r.forYou}</span>
              <button type="button" className="icon-button" aria-label={r.remove(rule.words)} disabled={remove.isPending} onClick={() => void ask(rule)}><TrashIcon /></button>
            </li>
          ))}
        </ul>
      ))}
      {remove.isError && <p className="error" role="alert">{errorText(remove.error)}</p>}
      <NewRule />
    </Sheet>
  );
}

function NewRule() {
  const t = useT();
  const r = t.rules;
  const { toast } = useFeedback();
  const [adding, setAdding] = useState(false);
  const [words, setWords] = useState('');
  const [category, setCategory] = useState('');
  const [shared, setShared] = useState(false);
  const add = useMoneyChange(
    () => apiFetch<{ rule: SortingRule; sorted: number }>('/v1/rules', { method: 'POST', body: JSON.stringify({ words, category, shared }) }),
    ({ sorted }) => {
      toast(r.added(sorted));
      setWords('');
      setAdding(false);
    },
  );
  const submit = (event: FormEvent) => {
    event.preventDefault();
    add.mutate();
  };
  if (!adding) return <button type="button" className="button wide" onClick={() => setAdding(true)}>{r.add}</button>;
  return (
    <form className="aside form" onSubmit={submit}>
      <h3>{r.add}</h3>
      <label className="field">
        <span>{r.words}</span>
        <input value={words} minLength={3} maxLength={80} required autoFocus onChange={(event) => setWords(event.target.value)} />
      </label>
      <CategorySelect label={r.category} value={category} onChange={setCategory} first={t.files.pickColumn} required />
      <label className="check">
        <input type="checkbox" checked={shared} onChange={(event) => setShared(event.target.checked)} />
        <span>{r.shared}<span className="hint">{r.sharedHint}</span></span>
      </label>
      {add.isError && <p className="error m-0" role="alert">{errorText(add.error)}</p>}
      <div className="button-row">
        <button type="submit" className="button primary" disabled={add.isPending}>{t.common.save}</button>
        <button type="button" className="button quiet" onClick={() => setAdding(false)}>{t.common.cancel}</button>
      </div>
    </form>
  );
}
