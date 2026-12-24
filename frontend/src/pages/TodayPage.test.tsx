import { describe, expect, it } from 'vitest';
import { ACCOUNTS_KEY, OUTLOOK_KEY, OVERVIEW_KEY } from '../hooks/useMoney';
import { render, text } from '../test/render';
import { GIRO, MEMBERS, OUTLOOK } from '../test/money';
import type { MoneyAccount, Outlook } from '../lib/types';
import { TodayPage } from './TodayPage';

const page = ({ accounts = [GIRO], open = 0, outlook = {} }: { accounts?: MoneyAccount[]; open?: number; outlook?: Partial<Outlook> } = {}) =>
  render(<TodayPage />, [[ACCOUNTS_KEY, { accounts, members: MEMBERS }], [OVERVIEW_KEY, { date: '2026-12-20', to_review: open }], [OUTLOOK_KEY, { ...OUTLOOK, ...outlook }]]);

const FREE = OUTLOOK.free!;

describe('TodayPage', () => {
  it('starts with the first account', () => {
    const shown = page({ accounts: [] });
    expect(text(shown)).toContain('Sonntag, 20. Dezember Noch kein Konto');
    expect(shown).toContain('href="/wealth?open=new"');
  });

  it('says what waits for an answer', () => {
    expect(text(page({ open: 1 }))).toContain('Zu prüfen 1 Frage ist offen');
    expect(text(page())).toContain('Alles ist zugeordnet.');
  });

  it('reckons what is free until payday, without the lines that are nothing', () => {
    const shown = text(page());
    expect(shown).toMatch(/Auf dem Girokonto 1\.235 €.*−130 €.*−400 €.*−100 €.*Frei bis zum Gehalt 605 €/);
    expect(shown).not.toContain('Noch nicht gebucht');
    expect(shown).toContain('60 €');
  });

  it('calls it by its name when it does not last, without a minus sign', () => {
    const shown = text(page({ outlook: { free: { ...FREE, free_cents: -4200, per_day_cents: 0 } } }));
    expect(shown).toContain('Fehlt bis zum Gehalt 42 €');
    expect(shown).not.toMatch(/\b0 € am Tag/);
  });

  it('shows no sum when no balance is known', () => {
    const shown = page({ outlook: { free: null, curve: [], low: null } });
    expect(shown).not.toContain('class="card feature');
    expect(shown).not.toContain('class="curve"');
    expect(shown).toContain('href="/wealth"');
  });

  it('puts the curve into words', () => {
    const shown = page();
    expect(shown).toMatch(/role="img" aria-label="[^"]*19\. Dezember[^"]*30\. Dezember[^"]*740[^"]*29\. Dezember/);
  });

  it('says how long the savings last, rounded down', () => {
    expect(text(page())).toMatch(/Notgroschen 2,5 Monate/);
    expect(text(page({ outlook: { emergency: { ...OUTLOOK.emergency, amount_cents: 199_900 } } }))).toContain('0,9');
    expect(text(page({ outlook: { emergency: { ...OUTLOOK.emergency, need_cents: null } } }))).toContain('5.000 €');
  });

  it('leads to the contracts that want a decision and to what comes', () => {
    const shown = page();
    expect(text(shown)).toContain('Handy');
    expect(shown.match(/href="\/fixed\?open=contract-\d+"/g)).toEqual(['href="/fixed?open=contract-7"', 'href="/fixed?open=contract-7"', 'href="/fixed?open=contract-9"']);
  });

  it('offers what it found before there are contracts', () => {
    expect(page({ outlook: { contracts: 0, suggestions: 6 } })).toContain('href="/fixed?open=suggestions"');
    expect(page({ outlook: { suggestions: 6 } })).not.toContain('open=suggestions');
  });
});
