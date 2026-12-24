import { useCategories } from '../hooks/useMoney';
import { useT } from '../i18n';
import type { CategoryKind } from '../lib/types';
import { categoryIcon } from './category-icons';

/** What fits an amount comes first: nobody looks for "Salary" at a purchase. */
const ORDER: Record<'out' | 'in', CategoryKind[]> = { out: ['expense', 'saving', 'transfer', 'income'], in: ['income', 'transfer', 'saving', 'expense'] };

interface ChipsProps {
  /** Of the booking: decides which kind comes first */
  cents: number;
  value: string | null;
  disabled?: boolean;
  onChoose: (key: string) => void;
}

/** Every category as a chip, by kind. */
export function CategoryChips({ cents, value, disabled, onChoose }: ChipsProps) {
  const c = useT().categories;
  const { categories } = useCategories();
  const kinds = ORDER[cents < 0 ? 'out' : 'in'].flatMap((kind) => categories.choices.filter((choice) => choice.kind === kind && choice.categories.length > 0));
  return kinds.map(({ kind, categories: found }) => (
    <fieldset key={kind} className="plain">
      <legend>{c.kinds[kind]}</legend>
      <div className="chips">
        {found.map(({ key }) => (
          <button key={key} type="button" className="chip" aria-pressed={key === value} disabled={disabled} onClick={() => onChoose(key)}>
            {categoryIcon(key)}{categories.nameOf(key)}
          </button>
        ))}
      </div>
    </fieldset>
  ));
}

interface SelectProps {
  label: string;
  value: string;
  onChange: (key: string) => void;
  /** Said first, with an empty value: "Automatic", "All categories" */
  first?: string;
  /** One more in front of the kinds, for the filter: bookings without a category */
  unsorted?: boolean;
  required?: boolean;
}

/** The same as a field of a form. */
export function CategorySelect({ label, value, onChange, first, unsorted, required }: SelectProps) {
  const c = useT().categories;
  const { categories } = useCategories();
  return (
    <label className="field">
      <span>{label}</span>
      <select value={value} onChange={(event) => onChange(event.target.value)} required={required}>
        {first !== undefined && <option value="">{first}</option>}
        {unsorted && <option value="none">{c.none}</option>}
        {categories.choices.map(({ kind, categories: found }) => found.length > 0 && (
          <optgroup key={kind} label={c.kinds[kind]}>
            {found.map(({ key }) => <option key={key} value={key}>{categories.nameOf(key)}</option>)}
          </optgroup>
        ))}
      </select>
    </label>
  );
}
