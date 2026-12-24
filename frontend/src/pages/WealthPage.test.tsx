import { describe, expect, it } from 'vitest';
import { ACCOUNTS_KEY, WEALTH_KEY } from '../hooks/useMoney';
import { render, text } from '../test/render';
import { GIRO, MEMBERS, SAVINGS, WEALTH } from '../test/money';
import type { MoneyAccount, Wealth } from '../lib/types';
import { WealthPage } from './WealthPage';

const page = (accounts: MoneyAccount[] = [GIRO, SAVINGS], wealth: Partial<Wealth> = {}) =>
  render(<WealthPage />, [[ACCOUNTS_KEY, { accounts, members: MEMBERS }], [WEALTH_KEY, { ...WEALTH, ...wealth }]]);

describe('WealthPage', () => {
  it('compares only with the time since the last account joined', () => {
    const shown = text(page());
    expect(shown).toContain('6.235 € 235 € mehr als Ende November');
    expect(shown).toContain('Reserve zählt seit November 2026 mit. Der Sprung dort ist kein Gewinn.');
  });

  it('says what is shared, and whose account it is', () => {
    const shown = text(page());
    expect(shown).toMatch(/Haushaltskonto DKB .*1.235 € gemeinsam/);
    expect(shown).toMatch(/Reserve .*von Sam · Stand 30. November 5.000 € nur Saldo/);
  });

  it('never shows a missing balance as zero', () => {
    const shown = text(page([{ ...GIRO, standing: null }], { total_cents: 0, months: [], joined: [], unknown: [1] }));
    expect(shown).toContain('Ohne Stand');
    expect(shown).not.toMatch(/(^| )0 €/);
  });

  it('keeps closed accounts apart', () => {
    expect(text(page([GIRO, { ...SAVINGS, archived: true }]))).toMatch(/Stillgelegt .*Reserve/);
  });
});
