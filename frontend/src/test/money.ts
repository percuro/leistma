import type { Pension, PensionAge, PensionMine, Booking, Category, Contract, Contracts, MoneyAccount, MonthGlance, Outlook, Review, Split, Wealth } from '../lib/types';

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
  purpose: 'Kürbis', booking_type: 'Ausgang', category: null, category_source: null, note: '', by_hand: false, trade: null, shared: null,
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

export const CONTRACT: Contract = {
  id: 7, account_id: 1, name: 'Handy', amount_cents: -3999, monthly_cents: -3999, every_months: 1, due_on: '2027-01-02', next_on: '2027-01-04',
  category: 'phone_internet', category_chosen: false, kind: 'expense', is_payday: false, is_joint: true, reserve: 'account', set_aside_cents: 0,
  term_ends_on: '2027-02-28', notice_count: 1, notice_unit: 'months', renews_months: 0,
  notice: { by: '2027-01-28', ends_on: '2027-02-28', otherwise: null, soon: true }, ends_on: null, note: '', state: 'runs', new_price: null, paid_after_end: null,
  payments: [{ booking_id: 21, day: '2026-12-02', amount_cents: -3999 }],
};

export const INSURANCE: Contract = {
  ...CONTRACT, id: 8, name: 'Kfz-Versicherung', amount_cents: -48000, monthly_cents: -4000, every_months: 12, due_on: '2027-03-01', next_on: '2027-03-01',
  category: 'insurance', set_aside_cents: 40000, term_ends_on: null, notice_count: null, notice: null, payments: [],
};

export const SALARY: Contract = {
  ...CONTRACT, id: 9, name: 'Gehalt', amount_cents: 250000, monthly_cents: 250000, due_on: '2026-12-30', next_on: '2026-12-30', category: 'salary', kind: 'income',
  is_payday: true, is_joint: false, term_ends_on: null, notice_count: null, notice: null, payments: [],
};

export const CONTRACTS: Contracts = {
  contracts: [INSURANCE, CONTRACT, SALARY], suggestions: [], monthly_costs_cents: 7999, monthly_income_cents: 250000, monthly_saving_cents: 0,
};

export const OUTLOOK: Outlook = {
  today: '2026-12-20', until: '2026-12-30', until_payday: true, days: 10,
  accounts: [{ account_id: 1, amount_cents: 123456, known_on: '2026-12-19' }], known_on: '2026-12-19',
  free: { free_cents: 60456, per_day_cents: 6046, on_accounts_cents: 123456, since_contracts_cents: 0, since_spending_cents: 0, due_cents: -13000, income_cents: 0, reserve_cents: -40000, buffer_cents: -10000 },
  daily_cents: 4000,
  curve: [{ day: '2026-12-19', amount_cents: 123456, known: true }, { day: '2026-12-20', amount_cents: 123456, known: false }, { day: '2026-12-29', amount_cents: 74456, known: false }, { day: '2026-12-30', amount_cents: 320456, known: false }],
  low: { day: '2026-12-29', amount_cents: 74456, known: false },
  coming: [{ contract_id: 7, account_id: 1, name: 'Strom', day: '2026-12-28', amount_cents: -13000, category: 'energy' }, { contract_id: 9, account_id: 1, name: 'Gehalt', day: '2026-12-30', amount_cents: 250000, category: 'salary' }],
  emergency: { accounts: [2], unknown: [], amount_cents: 500000, reserved_cents: 0, need_cents: 200000, target_months: 4 },
  notices: [{ kind: 'cancel', contract_id: 7, name: 'Handy', day: '2027-01-28', ends_on: '2027-02-28', otherwise: null }],
  contracts: 3, suggestions: 0,
  settings: { everyday_accounts: [1], emergency_accounts: [2], buffer_cents: 10000, emergency_months: 4 },
};

export const SPLIT: Split = {
  method: 'income', costs: [{ contract_id: 7, name: 'Handy', monthly_cents: 3999, paid_by: null }, { contract_id: 8, name: 'Kfz-Versicherung', monthly_cents: 4000, paid_by: 1 }],
  costs_cents: 7999, extra_cents: 0,
  shares: [
    { user_id: 1, name: 'Alex', takes_part: true, complete: true, share_cents: 4799, percent: 60, pays_cents: 4000, rest_cents: 799 },
    { user_id: 2, name: 'Sam', takes_part: true, complete: true, share_cents: 3200, percent: 40, pays_cents: 0, rest_cents: 3200 },
  ],
  left_cents: null, my_income_cents: 250000, my_fixed_cents: null, income_hint_cents: 250000,
};

export const MONTH: MonthGlance = {
  month: '2026-12', months: ['2026-12', '2026-11'], known_on: '2026-12-19',
  spent: [{ category: 'groceries', amount_cents: 48600, usual_cents: 61000 }, { category: null, amount_cents: 1990, usual_cents: null }],
  spent_cents: 50590, usual_cents: 61000, income_cents: 250000, saved_cents: 20000,
};

const age = (at: number, low: number, high: number, verdict: PensionAge['verdict'], change: number): PensionAge => ({
  age: at, year: 1985 + at, low_cents: low, high_cents: high, parts: { statutory_cents: low - 40000, company_cents: 10000, subsidised_cents: 0, own_cents: 30000 },
  need_cents: 240000, verdict, pension_age_months: Math.max(at, 63) * 12, pension_change: change, pension_gross_cents: 180000, savings_cents: 9000000,
});

export const MINE: PensionMine = {
  profile: {
    born_on: '1985-04-12', need_cents: 240000, need_hint_cents: 231000, wish_age: null, insured_since: 2004, insurance: 'pensioner', premium_cents: null, children: [2019],
    gets_child_allowance: true, church_tax: 0, accounts: [2], unknown: [], savings_cents: 500000, saving_cents: 25000, is_shared: false,
  },
  statements: [
    { id: 2, stated_on: '2025-12-31', points: 245123, income_cents: 5400000, promised_cents: 190000 },
    { id: 1, stated_on: '2024-12-31', points: 234000, income_cents: 5200000, promised_cents: null },
  ],
  provisions: [{ id: 5, name: 'Pensionskasse', kind: 'company', from_age: 67, amount_cents: 21000, increase_bp: 100, capital_cents: 0, monthly_cents: 0, stated_year: 2025 }],
  compared: { promised_cents: 190000, worked_out_cents: 193000, age_months: 804 },
};

export const PENSION: Pension = {
  person_id: 1, people: [{ id: 1, name: 'Alex', is_shared: false }, { id: 2, name: 'Sam', is_shared: true }], is_shown: true, missing: [],
  need_cents: 240000, wish_age: null, stated_on: '2025-12-31',
  ages: [age(63, 180000, 215000, 'short', -144), age(65, 199000, 238000, 'short', -72), age(67, 221000, 263000, 'tight', 0), age(70, 262000, 318000, 'enough', 180)],
  scenarios: [{
    id: 3, kind: 'part_time', from_year: 2028, months: 36, income_percent: 50, is_credited: true, saving_change_cents: 0, equity_cents: 0, relief_cents: 0, is_active: false, is_over: false,
    effects: [{ age: 63, low_cents: -5400, high_cents: -6100 }, { age: 67, low_cents: -5700, high_cents: -6400 }],
  }],
  assumptions: { prices_bp: 200, return_low_bp: 200, return_high_bp: 500, adjustment_low_bp: 100, adjustment_high_bp: 200, last_age: 95, changed: false },
  rules: { year: 2026, is_current: true, sources: [{ cite: '§ 77 SGB VI', url: 'https://www.gesetze-im-internet.de/sgb_6/__77.html' }] },
  mine: MINE,
};
