import type { Booking, Category, MoneyAccount, Review, Wealth } from '../lib/types';

/** Answers of the server for a small invented household. */
export const GIRO: MoneyAccount = {
  id: 1, name: 'Haushaltskonto', kind: 'giro', bank: 'dkb', owner_id: 1, mine: true, visibility: 'shared', reads_bookings: true, has_bookings: true,
  archived: false, standing: { amount_cents: 123456, known_on: '2026-12-20' }, iban_hint: '2051', last_booking_on: '2026-12-19', gaps: 0,
};

/** Of somebody else, who shares no more than the balance */
export const SAVINGS: MoneyAccount = {
  ...GIRO, id: 2, name: 'Reserve', kind: 'savings', bank: 'other', owner_id: 2, mine: false, visibility: 'balance', reads_bookings: false,
  standing: { amount_cents: 500000, known_on: '2026-11-30' }, iban_hint: null, last_booking_on: null,
};

export const MEMBERS = [{ id: 1, name: 'Alex' }, { id: 2, name: 'Sam' }];

export const BOOKING: Booking = {
  id: 10, account_id: 1, booked_on: '2026-12-19', value_on: '2026-12-19', amount_cents: -1990, counterparty: 'Hofladen Ott', counterparty_iban: null,
  purpose: 'Kürbis', booking_type: 'Ausgang', category: null, category_source: null, note: '', by_hand: false, trade: null,
};

const category = (key: string, kind: Category['kind']): Category => ({ key, kind, name: null, archived: false, count: 0 });

export const CATEGORIES: Category[] = [
  category('groceries', 'expense'), category('household', 'expense'), category('gifts', 'expense'), category('salary', 'income'), category('transfer', 'transfer'),
];

export const REVIEW: Review = {
  doubts: [],
  unsorted: [{ payee: 'hofladen ott', booking_ids: [10, 11], count: 2, sum_cents: -3190, latest: BOOKING, suggestions: ['groceries', 'household', 'gifts'], guess: null }],
  gaps: [],
  more: 0,
  total: 1,
};

export const WEALTH: Wealth = {
  total_cents: 623456,
  months: [{ day: '2026-10-31', total_cents: 100000 }, { day: '2026-11-30', total_cents: 600000 }, { day: '2026-12-20', total_cents: 623456 }],
  joined: [{ account_id: 2, day: '2026-11-30' }],
  unknown: [],
};
