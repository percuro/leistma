import { useId, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { Amount } from '../../components/Amount';
import { CategoryChips } from '../../components/CategoryChoice';
import { useFeedback } from '../../components/feedback-context';
import { queryState } from '../../components/queryState';
import { Sheet } from '../../components/Sheet';
import { useFormat } from '../../hooks/useFormat';
import { useCategories, useMoneyChange, useReview, type Categories } from '../../hooks/useMoney';
import { useSortBookings } from '../../hooks/useSortBookings';
import { useT } from '../../i18n';
import { apiFetch, errorText } from '../../lib/api';
import { payeeOf } from '../../lib/booking';
import type { Doubt, Gap, Unsorted } from '../../lib/types';
import { nameOf, type AccountsProps } from './account-names';

interface ReviewProps extends AccountsProps {
  show: (sheet: string) => void;
}

/** So many payees at first: the list of all bookings stands below. */
const FIRST = 4;

/** What is to be sorted by hand: which payee, and which bookings the answer is for. */
type Question = Pick<Unsorted, 'booking_ids' | 'sum_cents' | 'latest'>;

/** What leistma cannot decide by itself. One tap is an answer; for several bookings of one payee, too. */
export function Review({ accounts, show }: ReviewProps) {
  const { bookings: b, money: m } = useT();
  const id = useId();
  const heading = useRef<HTMLHeadingElement>(null);
  const [asking, setAsking] = useState<Question | null>(null);
  const [all, setAll] = useState(false);
  const answered = useRef<Question | null>(null);
  const { categories } = useCategories();
  const review = useReview();
  const sort = useSortBookings(() => {
    setAsking(null);
    // The answered question goes, and the focus would go with it
    heading.current?.focus();
  }, () => setAsking(answered.current));
  const answer = (question: Question, category: string) => {
    answered.current = question;
    sort.mutate({ ids: question.booking_ids, category });
  };
  const waiting = queryState([review], !!review.data);
  const { doubts = [], unsorted = [], gaps = [], more = 0 } = review.data ?? {};
  const empty = doubts.length + unsorted.length + gaps.length === 0;
  const shown = all ? unsorted : unsorted.slice(0, FIRST);
  const hidden = unsorted.length - shown.length;
  return (
    <section aria-labelledby={id}>
      <h2 className="label" id={id} ref={heading} tabIndex={-1}>{b.review}</h2>
      {waiting ?? (empty ? (
        <div className="group pad">
          <p>{b.allSorted}</p>
          <p className="sub">{b.allSortedText}</p>
        </div>
      ) : (
        <ul className="group">
          {doubts.map((doubt) => <DoubtItem key={`d${doubt.row_id}`} doubt={doubt} accounts={accounts} onDone={() => heading.current?.focus()} />)}
          {gaps.map((gap) => <GapItem key={`g${gap.account_id}-${gap.after}`} gap={gap} accounts={accounts} show={show} />)}
          {shown.map((item) => (
            <UnsortedItem key={`u${item.latest.id}`} item={item} accounts={accounts} categories={categories}
              busy={sort.isPending} onAnswer={(category) => answer(item, category)} onOther={() => setAsking(item)} />
          ))}
          {hidden > 0 && <li><button type="button" className="row show-more" onClick={() => setAll(true)}>{b.showMore(hidden)}</button></li>}
        </ul>
      ))}
      {sort.isError && <p className="error" role="alert">{errorText(sort.error)}</p>}
      {more > 0 && hidden === 0 && <p className="sub">{b.more(more)}</p>}
      {asking && (
        <Sheet name={payeeOf(asking.latest, m.noPayee)} title={b.whatFor} onClose={() => setAsking(null)}>
          <CategoryChips cents={asking.sum_cents} value={null} disabled={sort.isPending} onChoose={(category) => answer(asking, category)} />
        </Sheet>
      )}
    </section>
  );
}

interface UnsortedProps extends AccountsProps {
  item: Unsorted;
  categories: Categories;
  busy: boolean;
  onAnswer: (category: string) => void;
  onOther: () => void;
}

function UnsortedItem({ item, accounts, categories, busy, onAnswer, onOther }: UnsortedProps) {
  const { bookings: b, money: m } = useT();
  const format = useFormat();
  const { latest, count } = item;
  const payee = payeeOf(latest, m.noPayee);
  const day = format.dayMonth(latest.booked_on);
  return (
    <li className="check-item">
      <div className="top"><p className="title">{payee}</p><Amount cents={item.sum_cents} /></div>
      <p className="sub">{count > 1 ? b.several(count, day) : day} · {nameOf(accounts, latest.account_id)}</p>
      {latest.purpose && latest.purpose !== payee && <p className="sub words">{latest.purpose}</p>}
      <div className="chips" role="group" aria-label={b.categoryFor(payee)}>
        {item.suggestions.map((key) => (
          <button key={key} type="button" className={key === item.guess ? 'chip guess' : 'chip'} disabled={busy} onClick={() => onAnswer(key)}>
            {categories.nameOf(key)}
          </button>
        ))}
        <button type="button" className="chip" disabled={busy} onClick={onOther}>{b.otherCategory}</button>
      </div>
    </li>
  );
}

function DoubtItem({ doubt, accounts, onDone }: AccountsProps & { doubt: Doubt; onDone: () => void }) {
  const { bookings: b, money: m } = useT();
  const format = useFormat();
  const { toast } = useFeedback();
  const decide = useMoneyChange(
    (keep: 'one' | 'both') => apiFetch(`/v1/imports/rows/${doubt.row_id}/decide`, { method: 'POST', body: JSON.stringify({ keep }) }),
    (_, keep) => {
      onDone();
      toast(keep === 'one' ? b.keptOne : b.keptBoth);
    },
  );
  const busy = decide.isPending || decide.isSuccess;
  const payee = payeeOf(doubt, m.noPayee);
  const { resembles } = doubt;
  return (
    <li className="check-item">
      <div className="top"><p className="title">{payee}</p><Amount cents={doubt.amount_cents} /></div>
      <p className="sub">{format.dayMonth(doubt.booked_on)} · {nameOf(accounts, doubt.account_id)}</p>
      <p className="sub">{b.doubt(doubt.file_name)} {b.doubtLike(payeeOf(resembles, m.noPayee), format.dayMonth(resembles.booked_on), resembles.by_hand)}</p>
      <div className="chips" role="group" aria-label={b.doubtFor(payee)}>
        <button type="button" className="chip guess" disabled={busy} onClick={() => decide.mutate('one')}>{b.keepOne}</button>
        <button type="button" className="chip" disabled={busy} onClick={() => decide.mutate('both')}>{b.keepBoth}</button>
      </div>
      {decide.isError && <p className="error" role="alert">{errorText(decide.error)}</p>}
    </li>
  );
}

function GapItem({ gap, accounts, show }: ReviewProps & { gap: Gap }) {
  const { bookings: b } = useT();
  const format = useFormat();
  const more = gap.missing_cents > 0;
  return (
    <li className="check-item">
      <p className="title">{b.gapTitle(nameOf(accounts, gap.account_id))}</p>
      <p className="sub">{b.gap(format.dayMonth(gap.after), format.dayMonth(gap.until), format.amount(Math.abs(gap.missing_cents)), more)}</p>
      <div className="chips">
        <button type="button" className="chip" onClick={() => show('file')}>{b.readFile}</button>
        <Link className="chip" to={`/wealth?open=account-${gap.account_id}`} viewTransition>{b.gapAccount}</Link>
      </div>
    </li>
  );
}
