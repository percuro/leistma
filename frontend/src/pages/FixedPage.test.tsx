import { describe, expect, it } from 'vitest';
import { ACCOUNTS_KEY, CATEGORIES_KEY, CONTRACTS_KEY, SPLIT_KEY } from '../hooks/useMoney';
import { render, text } from '../test/render';
import { CATEGORIES, CONTRACT, CONTRACTS, GIRO, INSURANCE, MEMBERS, SALARY, SPLIT } from '../test/money';
import type { Contracts, MoneyAccount, Split } from '../lib/types';
import { FixedPage } from './FixedPage';

const page = ({ contracts = {}, split = {}, members = MEMBERS, accounts = [GIRO], at = '/fixed' }: { contracts?: Partial<Contracts>; split?: Partial<Split>; members?: typeof MEMBERS; accounts?: MoneyAccount[]; at?: string } = {}) =>
  render(<FixedPage />, [[ACCOUNTS_KEY, { accounts, members }], [CONTRACTS_KEY, { ...CONTRACTS, ...contracts }], [SPLIT_KEY, { ...SPLIT, ...split }], [CATEGORIES_KEY, CATEGORIES]], { at });

describe('FixedPage', () => {
  it('sums up a month and shows each contract by the month', () => {
    const shown = text(page());
    expect(shown).toContain('80 € im Monat, 3 % von dem, was hereinkommt');
    expect(shown).toMatch(/Verträge Kfz-Versicherung 480 € jährlich, nächstes Mal 1\. März 40 € Handy Nächstes Mal 4\. Januar 40 €/);
    expect(shown).toMatch(/Kommt herein Gehalt .*2\.500 €/);
  });

  it('shows how far the money for a yearly cost has come', () => {
    expect(text(page())).toMatch(/Rücklagen für Jahreskosten Kfz-Versicherung 1\. März, liegt auf dem Konto 400 € von 480 €/);
    expect(text(page({ contracts: { contracts: [{ ...INSURANCE, reserve: 'none' }] } }))).not.toContain('Rücklagen für');
  });

  it('says in time until when something can be cancelled', () => {
    expect(text(page())).toContain('Handy: Bis zum 28. Januar kannst du kündigen, sonst läuft der Vertrag weiter.');
    const cancelled = { ...CONTRACT, ends_on: '2027-02-28' };
    expect(text(page({ contracts: { contracts: [cancelled] } }))).not.toContain('kannst du kündigen');
    const paid = { ...cancelled, state: 'ended' as const, ends_on: '2026-10-31', paid_after_end: { booking_id: 1, day: '2026-12-02', amount_cents: -3999 } };
    const shown = text(page({ contracts: { contracts: [paid] } }));
    expect(shown).toContain('Handy: gekündigt, aber am 2. Dezember wieder abgebucht.');
    expect(shown).toContain('Beendet (1)');
  });

  it('shares the costs only where more than one person lives', () => {
    expect(text(page())).toMatch(/Wer trägt was Ändern Alex 48 € 60 % Sam 32 € 40 % Geteilt nach Einkommen\./);
    expect(text(page({ members: MEMBERS.slice(0, 1) }))).not.toContain('Wer trägt was');
  });

  it('names who has not said anything yet, but no income', () => {
    const shares = [SPLIT.shares[0], { ...SPLIT.shares[1], complete: false, share_cents: null, percent: null, rest_cents: null }];
    expect(text(page({ split: { shares } }))).toContain('Es fehlt noch das Einkommen von Sam.');
  });

  it('asks about what was found and starts with an empty page', () => {
    const found = { booking_id: 4, account_id: 1, name: 'Strom', amount_cents: -8900, every_months: 1 as const, next_on: '2027-01-02', category: 'energy', payments: [{ booking_id: 4, day: '2026-12-02', amount_cents: -8900 }], resembles: null };
    expect(text(page({ contracts: { suggestions: [found] } }))).toContain('Eine regelmäßige Zahlung gefunden Sind das Verträge?');
    expect(text(page({ contracts: { contracts: [] } }))).toContain('Noch keine Verträge');
    expect(text(page({ contracts: { contracts: [SALARY] } }))).not.toContain('Noch keine Verträge');
  });

  it('keeps a payment that comes once apart from what comes every month', () => {
    const washer = { ...CONTRACT, id: 10, name: 'Waschmaschine', amount_cents: -60000, monthly_cents: 0, every_months: 0 as const, due_on: '2027-01-15', next_on: '2027-01-15', term_ends_on: null, notice_count: null, notice: null, is_joint: false, payments: [] };
    const all = [INSURANCE, CONTRACT, SALARY];
    const shown = text(page({ contracts: { contracts: [...all, washer] } }));
    expect(shown).toContain('80 € im Monat');
    expect(shown).toMatch(/Einmal geplant Waschmaschine Am 15\. Januar −600 €/);
    const late = { ...washer, due_on: '2026-12-10' };
    expect(text(page({ contracts: { contracts: [...all, late] } }))).toMatch(/Waschmaschine Erwartet am 10\. Dezember, noch nicht gebucht/);
    const paid = { ...washer, due_on: '2026-12-10', next_on: null, state: 'ended' as const, payments: [{ booking_id: 30, day: '2026-12-11', amount_cents: -59900 }] };
    expect(text(page({ contracts: { contracts: [...all, paid] } }))).toMatch(/Beendet \(1\) Waschmaschine Gebucht am 11\. Dezember/);
    expect(text(page({ contracts: { contracts: [...all, { ...paid, payments: [] }] } }))).toContain('Geplant für den 10. Dezember, keine Buchung gefunden');
    expect(text(page({ contracts: { contracts: [washer] } }))).not.toContain('im Monat');
  });

  it('leads to the first account, without which there are no contracts', () => {
    expect(page({ contracts: { contracts: [] }, accounts: [] })).toContain('href="/wealth?open=new"');
    expect(page({ contracts: { contracts: [] } })).not.toContain('href="/wealth?open=new"');
  });
});
