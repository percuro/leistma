import { expect, type APIRequestContext, type Page } from '@playwright/test';
import { sheet, uniqueName } from './helpers';

/** The day so many days from now, as "2026-12-24". */
export function day(offset = 0): string {
  const date = new Date();
  date.setUTCDate(date.getUTCDate() + offset);
  return date.toISOString().slice(0, 10);
}

const german = (iso: string, year = 2) => `${iso.slice(8)}.${iso.slice(5, 7)}.${iso.slice(4 - year, 4)}`;
const euros = (cents: number) => new Intl.NumberFormat('de-DE', { minimumFractionDigits: 2 }).format(cents / 100);

export interface Line {
  day: string;
  cents: number;
  payee: string;
  purpose?: string;
}

let numbers = 0;

/** An account number with the right check digits that no other test has. */
export function newIban(): string {
  numbers += 1;
  const bban = `12030000${String(Date.now() % 1e8).padStart(8, '0')}${String(numbers % 100).padStart(2, '0')}`;
  return `DE${String(98n - (BigInt(`${bban}131400`) % 97n)).padStart(2, '0')}${bban}`;
}

/** A file as DKB writes it, with invented bookings. The first one ties its number to the account. */
export function dkbFile(iban: string, lines: Line[], balance?: { day: string; cents: number }) {
  const row = (...cells: string[]) => cells.map((cell) => `"${cell}"`).join(';');
  const text = [
    row('Girokonto', iban), '""',
    ...(balance ? [row(`Kontostand vom ${german(balance.day, 4)}:`, `${euros(balance.cents)} EUR`), '""'] : []),
    row('Buchungsdatum', 'Wertstellung', 'Status', 'Zahlungspflichtige*r', 'Zahlungsempfänger*in', 'Verwendungszweck', 'Umsatztyp', 'IBAN', 'Betrag (€)', 'Gläubiger-ID', 'Mandatsreferenz', 'Kundenreferenz'),
    ...lines.map(({ day: on, cents, payee, purpose = '' }) =>
      row(german(on), german(on), 'Gebucht', cents < 0 ? 'Alex Muster' : payee, cents < 0 ? payee : 'Alex Muster', purpose, cents < 0 ? 'Ausgang' : 'Eingang', '', `${euros(cents)} €`, '', '', '')),
  ].join('\r\n');
  return { name: 'Umsatzliste.csv', mimeType: 'text/csv', buffer: Buffer.from(`\ufeff${text}\r\n`, 'utf8') };
}

interface NewAccount {
  name: string;
  kind: string;
  bank: string;
  visibility: string;
  balance_cents: number | null;
}

/** An account over the API, for tests about something else. */
export async function account(request: APIRequestContext, values: Partial<NewAccount> = {}) {
  const response = await request.post('/api/v1/accounts', {
    data: { name: uniqueName('Konto'), kind: 'giro', bank: 'dkb', visibility: 'private', balance_cents: null, ...values },
  });
  expect(response.status(), await response.text()).toBe(201);
  return (await response.json()) as { id: number; name: string };
}

/** Reads a file in at the page; the sheet with the result stays open. */
export async function readFile(page: Page, accountId: number, file: ReturnType<typeof dkbFile>) {
  await page.goto(`/bookings?open=file&account=${accountId}`);
  await sheet(page).getByLabel('Datei (CSV oder CAMT)').setInputFiles(file);
  await sheet(page).getByRole('button', { name: 'Einlesen' }).click();
}
