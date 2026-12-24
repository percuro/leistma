import { expect, test, type Page } from '@playwright/test';
import { account, day, dkbFile, newIban, readFile } from './bank';
import { closeSheet, confirmDialog, joinByInvite, sheet, uniqueName } from './helpers';

const section = (page: Page, name: string) => page.getByRole('region', { name, exact: true });
const question = (page: Page, payee: string) => section(page, 'Zu prüfen').getByRole('listitem').filter({ hasText: payee });

/** Only the largest sums stand there at first; other tests leave questions too. */
async function allQuestions(page: Page) {
  await expect(section(page, 'Alle Buchungen')).toBeVisible();
  await page.waitForLoadState('networkidle');
  const more = page.getByRole('button', { name: /^\d+ weitere zeigen$/ });
  if (await more.isVisible()) await more.click();
}

test('a file from the bank: read in, sorted, read in again without anything twice, taken back', async ({ page, request }) => {
  const { id } = await account(request);
  const iban = newIban();
  const [market, unknown] = [uniqueName('REWE Markt'), uniqueName('Hofladen')];
  const lines = [
    { day: day(-9), cents: -4567, payee: market },
    { day: day(-5), cents: -1990, payee: unknown, purpose: 'Kürbis' },
    { day: day(-2), cents: -1200, payee: unknown, purpose: 'Eier' },
  ];
  await readFile(page, id, dkbFile(iban, lines, { day: day(-1), cents: 100000 }));
  await expect(sheet(page).getByText('3 neue Buchungen', { exact: true })).toBeVisible();
  await expect(sheet(page)).toContainText('Das ist der erste bekannte Stand.');
  await sheet(page).getByRole('button', { name: 'Fertig' }).click();

  // The market is known, the other payee is asked about once for both bookings
  await page.goto(`/bookings?account=${id}`);
  await expect(page.getByRole('listitem').filter({ hasText: market })).toContainText('Lebensmittel');
  await allQuestions(page);
  const asked = question(page, unknown);
  await expect(asked).toContainText('2 Buchungen');
  await asked.getByRole('button', { name: 'Lebensmittel' }).click();
  await expect(asked).toHaveCount(0);
  await expect(page.getByText('Zugeordnet: Lebensmittel')).toBeVisible();
  await expect(page.getByRole('main').getByRole('listitem').filter({ hasText: unknown }).first()).toContainText('Lebensmittel');

  // The same file with one more booking; the balance no longer fits
  await readFile(page, id, dkbFile(iban, [...lines, { day: day(-1), cents: -500, payee: market }], { day: day(0), cents: 90000 }));
  await expect(sheet(page).getByText('Eine neue Buchung', { exact: true })).toBeVisible();
  await expect(sheet(page)).toContainText('eine neu, 3 gab es schon');

  // Taken back: what the first file has stays
  await page.goto('/bookings?open=imports');
  await sheet(page).getByRole('listitem').first().getByRole('button').click();
  await sheet(page).getByRole('button', { name: 'Datei zurücknehmen' }).click();
  await confirmDialog(page, 'Datei zurücknehmen');
  await page.goto(`/bookings?account=${id}`);
  await expect(page.getByText('3 Buchungen, zusammen −77,57 €')).toBeVisible();
});

test('a file of a bank leistma does not know: the columns are asked for once', async ({ page, request }) => {
  const { id } = await account(request, { bank: 'other' });
  const payee = uniqueName('Buchladen');
  const file = (on: string, cents: string) => ({
    name: 'export.csv', mimeType: 'text/csv',
    buffer: Buffer.from(`Datum;Wer;Wofür;Umsatz\n${on.slice(8)}.${on.slice(5, 7)}.${on.slice(0, 4)};${payee};Geschenk;${cents}\n`, 'utf8'),
  });
  await readFile(page, id, file(day(-3), '-24,90'));
  const form = sheet(page);
  await expect(form.getByText('Was steht in welcher Spalte?', { exact: true })).toBeVisible();
  await form.getByLabel('Tag der Buchung').selectOption('Datum');
  await form.getByLabel('Betrag').selectOption('Umsatz');
  await form.getByLabel('Name').selectOption('Wer');
  await form.getByLabel('Verwendungszweck').selectOption('Wofür');
  await expect(form).toContainText(`Zum Beispiel: ${payee}`);
  await form.getByRole('button', { name: 'Einlesen' }).click();
  await expect(form.getByText('Eine neue Buchung', { exact: true })).toBeVisible();
  await readFile(page, id, file(day(-1), '-10,00'));
  await expect(form.getByText('Eine neue Buchung', { exact: true })).toBeVisible();
});

test('a booking typed in by hand meets the same one from a file', async ({ page, request }) => {
  const { id, name } = await account(request);
  const payee = uniqueName('Gärtnerei');
  await page.goto('/bookings?open=new');
  const form = sheet(page);
  await form.getByLabel('Betrag in Euro').fill('39,90');
  await form.getByLabel('An wen oder von wem').fill(payee);
  await form.getByLabel('Konto').selectOption({ label: name });
  await form.getByRole('button', { name: 'Speichern' }).click();
  await expect(sheet(page)).toHaveCount(0);

  await readFile(page, id, dkbFile(newIban(), [{ day: day(0), cents: -3990, payee: `${payee} GmbH` }]));
  await expect(sheet(page)).toContainText('eine ist unklar');
  await closeSheet(page);
  await allQuestions(page);
  const doubt = question(page, `${payee} GmbH`).filter({ hasText: 'von Hand eingetragen' });
  await doubt.getByRole('button', { name: 'Dieselbe, nur eine behalten' }).click();
  await expect(doubt).toHaveCount(0);
  await page.goto(`/bookings?account=${id}`);
  await expect(page.getByText('Eine Buchung: −39,90 €')).toBeVisible();
});

test('a booking: another category, a note, removed and back again', async ({ page, request }) => {
  const { id } = await account(request);
  const payee = uniqueName('Kiosk');
  await readFile(page, id, dkbFile(newIban(), [{ day: day(-1), cents: -350, payee }]));
  await expect(sheet(page).getByText('Eine neue Buchung', { exact: true })).toBeVisible();
  await page.goto(`/bookings?account=${id}`);
  const booking = page.getByRole('main').getByRole('button').filter({ hasText: payee });
  await booking.click();
  await sheet(page).getByRole('button', { name: 'Freizeit' }).click();
  await expect(sheet(page)).toContainText('Von Hand gewählt');
  await sheet(page).getByLabel('Notiz').fill('Zeitung');
  await sheet(page).getByRole('button', { name: 'Speichern' }).click();
  await expect(page.getByText('Gespeichert')).toBeVisible();
  await sheet(page).getByRole('button', { name: 'Buchung entfernen' }).click();
  await confirmDialog(page, 'Buchung entfernen');
  await expect(booking).toHaveCount(0);
  await page.getByRole('button', { name: 'Zurückholen' }).click();
  await expect(booking).toBeVisible();
});

test('bookings of a private account stay with their owner', async ({ page, request, browser }) => {
  const iban = newIban();
  const mine = await account(request);
  const shared = await account(request, { visibility: 'shared' });
  const [secret, common] = [uniqueName('Goldschmied'), uniqueName('Baumarkt')];
  await readFile(page, mine.id, dkbFile(iban, [{ day: day(-1), cents: -20000, payee: secret }]));
  await expect(sheet(page).getByText('Eine neue Buchung', { exact: true })).toBeVisible();
  await readFile(page, shared.id, dkbFile(iban, [{ day: day(-1), cents: -8000, payee: common }]));
  // The number in the file belongs to the first account; the app does not guess
  await expect(sheet(page).getByRole('alert')).toBeVisible();
  const typed = await request.post('/api/v1/bookings', { data: { account_id: shared.id, booked_on: day(-1), amount_cents: -8000, counterparty: common } });
  expect(typed.status(), await typed.text()).toBe(201);

  const other = await joinByInvite(browser, request, 'Jonas');
  await other.page.goto('/bookings');
  await allQuestions(other.page);
  await expect(question(other.page, common)).toBeVisible();
  await expect(other.page.getByText(secret)).toHaveCount(0);
  await other.page.getByRole('searchbox', { name: 'Buchungen suchen' }).fill(secret);
  await expect(other.page.getByText('Keine Buchung passt dazu.')).toBeVisible();
  await other.context.close();
});
