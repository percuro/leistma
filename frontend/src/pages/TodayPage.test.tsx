import { describe, expect, it } from 'vitest';
import { ACCOUNTS_KEY, OVERVIEW_KEY } from '../hooks/useMoney';
import { render, text } from '../test/render';
import { GIRO, MEMBERS } from '../test/money';
import type { MoneyAccount } from '../lib/types';
import { TodayPage } from './TodayPage';

const page = (accounts: MoneyAccount[], open: number) =>
  render(<TodayPage />, [[ACCOUNTS_KEY, { accounts, members: MEMBERS }], [OVERVIEW_KEY, { date: '2026-12-20', to_review: open }]]);

describe('TodayPage', () => {
  it('starts with the first account', () => {
    const shown = page([], 0);
    expect(text(shown)).toContain('Sonntag, 20. Dezember Noch kein Konto');
    expect(shown).toContain('href="/wealth?open=new"');
  });

  it('says what waits for an answer', () => {
    expect(text(page([GIRO], 1))).toContain('Zu prüfen 1 Frage ist offen');
    expect(text(page([GIRO], 0))).toContain('Alles ist zugeordnet.');
  });
});
