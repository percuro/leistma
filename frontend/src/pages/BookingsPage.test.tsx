import { describe, expect, it } from 'vitest';
import { ACCOUNTS_KEY, bookingsKey, CATEGORIES_KEY, IMPORTS_KEY, monthKey, REVIEW_KEY, RULES_KEY } from '../hooks/useMoney';
import { render, text } from '../test/render';
import { BOOKING, CATEGORIES, GIRO, MEMBERS, MONTH, REVIEW, SAVINGS } from '../test/money';
import type { MoneyAccount, MonthGlance, Review } from '../lib/types';
import { BookingsPage } from './BookingsPage';

const NO_FILTER = { account: '', category: '', month: '', search: '' };

const page = ({ accounts = [GIRO, SAVINGS], review = {}, month = {} }: { accounts?: MoneyAccount[]; review?: Partial<Review>; month?: Partial<MonthGlance> } = {}) =>
  render(<BookingsPage />, [
    [ACCOUNTS_KEY, { accounts, members: MEMBERS }], [CATEGORIES_KEY, CATEGORIES], [REVIEW_KEY, { ...REVIEW, ...review }], [IMPORTS_KEY, []], [RULES_KEY, []], [monthKey('2026-12'), { ...MONTH, ...month }],
    [bookingsKey(NO_FILTER), { pages: [{ bookings: [BOOKING, { ...BOOKING, id: 9, booked_on: '2026-12-17', category: 'groceries' }], next: null, count: 2, sum_cents: -3980 }], pageParams: [''] }],
  ]);

const payees = (n: number) => Array.from({ length: n }, (_, index) => ({ ...REVIEW.unsorted[0], payee: `p${index}`, latest: { ...BOOKING, id: 100 + index } }));

describe('BookingsPage', () => {
  it('sends people without an account to make one', () => {
    const shown = page({ accounts: [SAVINGS] });
    expect(text(shown)).toContain('Lege zuerst eines an');
    expect(shown).toContain('href="/wealth?open=new"');
  });

  it('asks once for all bookings of a payee and proposes without pretending to know', () => {
    const shown = page();
    expect(text(shown)).toContain('Hofladen Ott −31,90 € 2 Buchungen, zuletzt 19. Dezember · Haushaltskonto');
    expect(shown).not.toContain('chip guess');
    expect(page({ review: { unsorted: [{ ...REVIEW.unsorted[0], guess: 'groceries' }] } })).toContain('chip guess');
  });

  it('shows the largest questions first, the others on demand', () => {
    expect(text(page({ review: { unsorted: payees(4) } }))).not.toContain('weitere zeigen');
    expect(text(page({ review: { unsorted: payees(6) } }))).toContain('2 weitere zeigen');
  });

  it('names a gap with both days and the direction', () => {
    const gap = { account_id: 1, after: '2026-11-02', until: '2026-11-30', missing_cents: -5000 };
    expect(text(page({ review: { unsorted: [], gaps: [gap] } }))).toContain('Zwischen 2. November und 30. November ist 50,00 € weniger auf dem Konto, als die Buchungen sagen.');
  });

  it('lists the bookings by day', () => {
    const shown = text(page());
    expect(shown).toMatch(/Gestern Hofladen Ott Noch nicht zugeordnet · Haushaltskonto −19,90 €/);
    expect(shown).toMatch(/Donnerstag, 17. Dezember Hofladen Ott Lebensmittel/);
  });

  it('compares the running month with what is usual', () => {
    const shown = text(page());
    expect(shown).toMatch(/Dezember bis heute Lebensmittel üblich im ganzen Monat: 610 € 486 €/);
    expect(shown).toContain('Zusammen 506 €, dazu 200 € gespart');
    expect(text(page({ month: { known_on: '2026-12-10' } }))).not.toContain('Dezember bis heute');
    expect(text(page({ month: { months: [], spent: [] } }))).not.toContain('Dezember bis heute');
  });
});
