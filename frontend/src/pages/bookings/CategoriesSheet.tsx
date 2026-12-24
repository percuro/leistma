import { useState, type FormEvent } from 'react';
import { categoryIcon } from '../../components/category-icons';
import { queryState } from '../../components/queryState';
import { Sheet } from '../../components/Sheet';
import { useCategories, useMoneyChange } from '../../hooks/useMoney';
import { useT } from '../../i18n';
import { apiFetch, errorText } from '../../lib/api';
import type { Category, CategoryKind } from '../../lib/types';

/** The built-in categories to look at, and the household's own to change. */
export function CategoriesSheet({ onClose }: { onClose: () => void }) {
  const c = useT().categories;
  const { query, categories } = useCategories();
  const own = categories.all.filter((category) => category.name !== null);
  return (
    <Sheet name={c.title} title={c.sheetTitle} text={c.intro} onClose={onClose}>
      {queryState([query], !!query.data) ?? (
        <>
          <section>
            <h3>{c.own}</h3>
            {own.length === 0 ? <p className="subtle">{c.noOwn}</p> : <ul className="list">{own.map((category) => <OwnCategory key={category.key} category={category} />)}</ul>}
          </section>
          <NewCategory />
          {categories.choices.map(({ kind, categories: found }) => (
            <section key={kind} className="aside">
              <h3>{c.kinds[kind]}</h3>
              <ul className="list">
                {found.filter((category) => category.name === null).map((category) => (
                  <li key={category.key} className="row">
                    <span className="row-icon">{categoryIcon(category.key)}</span>
                    <span className="main">
                      <span className="title">{categories.nameOf(category.key)}</span>
                      <span className="meta">{c.used(category.count)}</span>
                    </span>
                  </li>
                ))}
              </ul>
            </section>
          ))}
        </>
      )}
    </Sheet>
  );
}

function OwnCategory({ category }: { category: Category }) {
  const t = useT();
  const c = t.categories;
  const [name, setName] = useState<string | null>(null);
  const change = useMoneyChange(
    (values: { name?: string; archived?: boolean }) => apiFetch<Category>(`/v1/categories/${category.key}`, { method: 'PATCH', body: JSON.stringify(values) }),
    () => setName(null),
  );
  const submit = (event: FormEvent) => {
    event.preventDefault();
    if (name) change.mutate({ name });
  };
  const error = change.isError && <p className="error m-0" role="alert">{errorText(change.error)}</p>;
  if (name !== null) {
    return (
      <li className="row wrap">
        <form className="form main" onSubmit={submit}>
          <label className="field">
            <span>{t.common.name}</span>
            <input value={name} maxLength={40} required autoFocus onChange={(event) => setName(event.target.value)} />
          </label>
          {error}
          <div className="button-row">
            <button type="submit" className="button primary" disabled={change.isPending}>{t.common.save}</button>
            <button type="button" className="button quiet" onClick={() => setName(null)}>{t.common.cancel}</button>
          </div>
        </form>
      </li>
    );
  }
  return (
    <li className="row wrap">
      <span className="row-icon">{categoryIcon(category.key)}</span>
      <span className="main">
        <span className="title">{category.name}</span>
        <span className="meta">{[c.kinds[category.kind], category.archived ? c.hidden : c.used(category.count)].join(' · ')}</span>
        {error}
      </span>
      <span className="button-row">
        <button type="button" className="button small" onClick={() => setName(category.name)}>{c.rename}</button>
        <button type="button" className="button small quiet" disabled={change.isPending} onClick={() => change.mutate({ archived: !category.archived })}>
          {category.archived ? c.showAgain : c.hide}
        </button>
      </span>
    </li>
  );
}

const KINDS: Exclude<CategoryKind, 'transfer'>[] = ['expense', 'income', 'saving'];

function NewCategory() {
  const t = useT();
  const c = t.categories;
  const [adding, setAdding] = useState(false);
  const [name, setName] = useState('');
  const [kind, setKind] = useState<CategoryKind>('expense');
  const add = useMoneyChange(
    () => apiFetch<Category>('/v1/categories', { method: 'POST', body: JSON.stringify({ name, kind }) }),
    () => {
      setName('');
      setAdding(false);
    },
  );
  const submit = (event: FormEvent) => {
    event.preventDefault();
    add.mutate();
  };
  if (!adding) return <button type="button" className="button wide" onClick={() => setAdding(true)}>{c.add}</button>;
  return (
    <form className="aside form" onSubmit={submit}>
      <h3>{c.add}</h3>
      <label className="field">
        <span>{t.common.name}</span>
        <input value={name} maxLength={40} required autoFocus onChange={(event) => setName(event.target.value)} />
      </label>
      <div className="chips" role="group" aria-label={c.kind}>
        {KINDS.map((key) => <button key={key} type="button" className="chip" aria-pressed={key === kind} onClick={() => setKind(key)}>{c.kinds[key]}</button>)}
      </div>
      {add.isError && <p className="error m-0" role="alert">{errorText(add.error)}</p>}
      <div className="button-row">
        <button type="submit" className="button primary" disabled={add.isPending}>{t.common.save}</button>
        <button type="button" className="button quiet" onClick={() => setAdding(false)}>{t.common.cancel}</button>
      </div>
    </form>
  );
}
