import { describe, expect, it } from 'vitest';
import { ACCOUNTS_KEY, OUTLOOK_KEY, OVERVIEW_KEY } from '../hooks/useMoney';
import { render, text } from '../test/render';
import { GIRO, MEMBERS, OUTLOOK } from '../test/money';
import type { MoneyAccount, Outlook } from '../lib/types';
import { TodayPage } from './TodayPage';

const page = ({ accounts = [GIRO], members = MEMBERS, open = 0, outlook = {} }: { accounts?: MoneyAccount[]; members?: typeof MEMBERS; open?: number; outlook?: Partial<Outlook> } = {}) =>
  render(<TodayPage />, [[ACCOUNTS_KEY, { accounts, members }], [OVERVIEW_KEY, { date: '2026-12-20', to_review: open }], [OUTLOOK_KEY, { ...OUTLOOK, ...outlook }]]);

const FREE = OUTLOOK.free!;
/** Nothing is known yet */
const NEW: Partial<Outlook> = { accounts: [], known_on: null, free: null, daily_cents: null, curve: [], low: null, coming: [], notices: [], contracts: 0, emergency: { ...OUTLOOK.emergency, accounts: [], amount_cents: null } };

describe('TodayPage', () => {
  it('starts with one step of three, and with nothing else', () => {
    const shown = page({ accounts: [], outlook: NEW });
    expect(text(shown)).toMatch(/^Sonntag, 20\. Dezember Drei Schritte bis zu deiner Zahl 1 Girokonto anlegen .* Konto anlegen 2 Stand eintragen oder Datei einlesen 3 Fixkosten und Gehalt eintragen Was sehen die anderen\?/);
    expect(shown.match(/href="[^"]*"/g)).toEqual(['href="/wealth?open=new"']);
    expect(text(page({ accounts: [], members: MEMBERS.slice(0, 1), outlook: NEW }))).not.toContain('Was sehen die anderen?');
  });

  it('goes on to the balance, typed in or from a file', () => {
    const shown = page({ outlook: { ...NEW, accounts: [{ account_id: 1, amount_cents: null, known_on: null }] } });
    expect(text(shown)).toMatch(/Noch zwei Schritte bis zu deiner Zahl Girokonto anlegen Erledigt 2 Stand eintragen/);
    expect(shown.match(/href="[^"]*"/g)).toEqual(['href="/wealth?open=account-1"', 'href="/bookings?open=file&amp;account=1"']);
  });

  it('shows the number as soon as there is one, and the last step below it', () => {
    const shown = page({ outlook: { contracts: 0 } });
    expect(text(shown)).toMatch(/Frei bis zum Gehalt 605 €.*Noch ein Schritt, dann stimmt die Zahl.*3 Fixkosten und Gehalt eintragen Miete/);
    expect(shown).toContain('href="/fixed?open=new"');
    expect(text(page())).not.toContain('Schritt');
  });

  it('offers accounts that do not count yet', () => {
    expect(text(page({ outlook: NEW }))).toContain('Vorhandenes wählen');
  });

  it('says what waits for an answer, and nothing when nothing does', () => {
    expect(text(page({ open: 1 }))).toContain('Zu prüfen 1 Frage ist offen');
    expect(text(page())).not.toContain('Zu prüfen');
  });

  it('says of which day the number is, and asks for a newer one after two weeks', () => {
    expect(text(page())).toContain('Davon lebst du: Einkäufe sind noch nicht abgezogen. Stand vom 19. Dezember.');
    const old = { known_on: '2026-12-03', accounts: [{ account_id: 1, amount_cents: 123456, known_on: '2026-12-03' }] };
    const typed = page({ accounts: [{ ...GIRO, last_booking_on: null }], outlook: old });
    expect(text(typed)).toContain('Der Stand ist vom 3. Dezember Neuen Stand eintragen');
    expect(typed).toContain('href="/wealth?open=account-1"');
    const read = page({ accounts: [{ ...GIRO, last_booking_on: '2026-12-02' }], outlook: old });
    expect(text(read)).toContain('Neue Datei einlesen');
    expect(read).toContain('href="/bookings?open=file&amp;account=1"');
    expect(text(page({ outlook: { known_on: '2026-12-06', accounts: [{ account_id: 1, amount_cents: 123456, known_on: '2026-12-06' }] } }))).not.toContain('Der Stand ist vom');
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
    const shown = page({ outlook: { free: null, curve: [], low: null, accounts: [{ account_id: 1, amount_cents: null, known_on: null }] } });
    expect(shown).not.toContain('class="card feature');
    expect(shown).not.toContain('class="curve"');
    expect(shown).toContain('href="/wealth?open=account-1"');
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

  it('has one quiet line for savings that nobody has chosen yet', () => {
    const shown = page({ outlook: { emergency: { ...OUTLOOK.emergency, amount_cents: null } } });
    expect(text(shown)).toMatch(/Notgroschen Welches Konto ist dafür da\?$/);
    expect(shown).not.toContain('Notgroschen ansehen');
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
