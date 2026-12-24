import { useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { UploadIcon } from '../components/MoneyIcons';
import { queryState } from '../components/queryState';
import { useAccounts, useCategories } from '../hooks/useMoney';
import { useOpenSheet } from '../hooks/useOpenSheet';
import { useT } from '../i18n';
import type { Booking } from '../lib/types';
import { BookingList } from './bookings/BookingList';
import { BookingSheet } from './bookings/BookingSheet';
import { CategoriesSheet } from './bookings/CategoriesSheet';
import { FileSheet } from './bookings/FileSheet';
import { FilterSheet } from './bookings/FilterSheet';
import { ImportSheet, ImportsSheet, LastImports } from './bookings/Imports';
import { MonthGlance } from './bookings/MonthGlance';
import { NewBooking } from './bookings/NewBooking';
import { Review } from './bookings/Review';
import { RulesSheet } from './bookings/RulesSheet';
import { SortingRows } from './bookings/SortingRows';
import { useFilter } from './bookings/useFilter';

/** What came in and went out: first what leistma is unsure about, then everything by day. */
export function BookingsPage() {
  const t = useT();
  const [open, show] = useOpenSheet();
  // Not in the address: a booking alone cannot be fetched, only the list it stands in
  const [booking, setBooking] = useState<Booking | null>(null);
  const list = useRef<HTMLDivElement>(null);
  const [, filter] = useFilter();
  const accounts = useAccounts();
  const { query } = useCategories();
  const waiting = queryState([accounts, query], !!accounts.data && !!query.data);
  const readable = accounts.data?.accounts.filter((account) => account.reads_bookings && account.has_bookings) ?? [];
  const close = () => show(null);
  const look = (category: string, month: string) => {
    filter({ account: '', search: '', category, month });
    list.current?.scrollIntoView({ block: 'start' });
  };
  const head = (
    <div className="page-head">
      <h1>{t.nav.bookings}</h1>
      {readable.length > 0 && <button type="button" className="button primary" onClick={() => show('file')}><UploadIcon />{t.bookings.readFile}</button>}
    </div>
  );
  if (waiting) return <>{head}{waiting}</>;
  if (readable.length === 0) {
    return (
      <>
        {head}
        <p className="subtle">{t.bookings.noAccounts}</p>
        <Link className="button primary" to="/wealth?open=new" viewTransition>{t.wealth.add}</Link>
      </>
    );
  }
  return (
    <>
      {head}
      <div className="settings long-right">
        <div>
          <Review accounts={readable} show={show} />
          <MonthGlance onChoose={look} />
        </div>
        <div ref={list} className="list-start">
          <BookingList accounts={readable} show={show} onOpen={setBooking} />
        </div>
        <div>
          <LastImports accounts={readable} show={show} />
          <SortingRows show={show} />
        </div>
      </div>
      {open === 'file' && <FileSheet accounts={readable} onClose={close} />}
      {open === 'new' && <NewBooking accounts={readable} onClose={close} />}
      {open === 'filter' && <FilterSheet accounts={readable} />}
      {open === 'imports' && <ImportsSheet accounts={readable} show={show} onClose={close} />}
      {open?.startsWith('import-') && <ImportSheet key={open} id={Number(open.slice('import-'.length))} accounts={readable} onClose={close} />}
      {open === 'categories' && <CategoriesSheet onClose={close} />}
      {open === 'rules' && <RulesSheet onClose={close} />}
      {booking && <BookingSheet key={booking.id} booking={booking} accounts={readable} shared={accounts.data!.members.length > 1} onChange={setBooking} onClose={() => setBooking(null)} />}
    </>
  );
}
