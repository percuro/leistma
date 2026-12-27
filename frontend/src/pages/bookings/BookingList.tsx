import { useEffect, useId, useState } from 'react';
import { Amount } from '../../components/Amount';
import { categoryIcon } from '../../components/category-icons';
import { PlusIcon, SlidersIcon } from '../../components/Icons';
import { queryState } from '../../components/queryState';
import { useDayName } from '../../hooks/useDayName';
import { useFormat } from '../../hooks/useFormat';
import { useBookings, useCategories } from '../../hooks/useMoney';
import { useT } from '../../i18n';
import { payeeOf } from '../../lib/booking';
import type { Booking } from '../../lib/types';
import { nameOf, type AccountsProps } from './account-names';
import { useFilter } from './useFilter';

interface BookingListProps extends AccountsProps {
  show: (sheet: string) => void;
  onOpen: (booking: Booking) => void;
}

/** Bookings in the order of the list, those of one day together. */
function byDay(bookings: Booking[]): [string, Booking[]][] {
  const days: [string, Booking[]][] = [];
  for (const booking of bookings) {
    const last = days.at(-1);
    if (last?.[0] === booking.booked_on) last[1].push(booking);
    else days.push([booking.booked_on, [booking]]);
  }
  return days;
}

export function BookingList({ accounts, show, onOpen }: BookingListProps) {
  const { bookings: b, money: m } = useT();
  const id = useId();
  const format = useFormat();
  const dayName = useDayName();
  const { categories } = useCategories();
  const [filter, change] = useFilter();
  const query = useBookings(filter);
  const pages = query.data?.pages;
  const waiting = queryState([query], !!pages);
  const filtered = Object.values(filter).some(Boolean);
  const found = pages?.flatMap((page) => page.bookings) ?? [];
  return (
    <>
      <section aria-labelledby={id}>
        <div className="label-row">
          <h2 className="label" id={id}>{b.all}</h2>
          <button type="button" className="button small quiet" aria-label={b.newByHand} onClick={() => show('new')}><PlusIcon />{b.byHand}</button>
        </div>
        <div className="find">
          <SearchField key={filter.search ? 'some' : 'none'} value={filter.search} onChange={(search) => change({ search })} />
          <button type="button" className="button" onClick={() => show('filter')}><SlidersIcon />{b.filter}</button>
        </div>
        <ActiveFilters accounts={accounts} />
        {filtered && pages && (
          <p className="sub found" role="status">
            {pages[0].count === 0 ? b.noneFound : b.found(format.number(pages[0].count), pages[0].count === 1, format.amount(pages[0].sum_cents))}
          </p>
        )}
        {!filtered && pages && found.length === 0 && <p className="subtle">{b.none}</p>}
      </section>
      {waiting ?? byDay(found).map(([day, bookings]) => (
        <section key={day} aria-label={dayName(day)}>
          <h3 className="label">{dayName(day)}</h3>
          <ul className="group">
            {bookings.map((booking) => (
              <li key={booking.id}>
                <button type="button" className="row" onClick={() => onOpen(booking)}>
                  <span className="row-icon">{categoryIcon(booking.category)}</span>
                  <span className="main">
                    <span className="title">{payeeOf(booking, m.noPayee)}</span>
                    <span className="meta">{categories.nameOf(booking.category)} · {nameOf(accounts, booking.account_id)}{booking.shared && ` · ${b.shared}`}</span>
                  </span>
                  <Amount cents={booking.amount_cents} />
                </button>
              </li>
            ))}
          </ul>
        </section>
      ))}
      {query.hasNextPage && (
        <button type="button" className="button wide" disabled={query.isFetchingNextPage} onClick={() => void query.fetchNextPage()}>{b.loadMore}</button>
      )}
    </>
  );
}

/** Asks only when the typing pauses, not for every letter. */
function SearchField({ value, onChange }: { value: string; onChange: (value: string) => void }) {
  const b = useT().bookings;
  const [text, setText] = useState(value);
  useEffect(() => {
    if (text.trim() === value) return undefined;
    const wait = setTimeout(() => onChange(text.trim()), 300);
    return () => clearTimeout(wait);
  }, [text, value, onChange]);
  return <input type="search" aria-label={b.search} placeholder={b.searchHint} value={text} onChange={(event) => setText(event.target.value)} enterKeyHint="search" />;
}

function ActiveFilters({ accounts }: AccountsProps) {
  const b = useT().bookings;
  const format = useFormat();
  const { categories } = useCategories();
  const [filter, change] = useFilter();
  const active = [
    ['account', filter.account && nameOf(accounts, Number(filter.account))],
    ['category', filter.category && categories.nameOf(filter.category === 'none' ? null : filter.category)],
    ['month', filter.month && format.month(`${filter.month}-01`)],
  ].filter(([, words]) => words);
  if (active.length === 0) return null;
  return (
    <div className="chips active-filters">
      {active.map(([name, words]) => (
        <button key={name} type="button" className="chip" aria-label={b.without(words)} onClick={() => change({ [name]: '' })}>{words}<PlusIcon /></button>
      ))}
    </div>
  );
}
