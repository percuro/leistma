import { expect, test, type APIRequestContext, type Browser, type Page } from '@playwright/test';
import { account, day, dkbFile, newIban, readFile } from './bank';
import { joinByInvite, sheet, uniqueName } from './helpers';

const section = (page: Page, name: string | RegExp) => page.getByRole('region', { name, exact: typeof name === 'string' });
const row = (page: Page, name: string) => page.getByRole('main').getByRole('listitem').filter({ hasText: name });

/** The same day so many months earlier; the last one where a month is too short. */
function monthsBefore(iso: string, months: number): string {
  const [year, month, date] = iso.split('-').map(Number);
  const last = new Date(Date.UTC(year, month - months, 0)).getUTCDate();
  return new Date(Date.UTC(year, month - 1 - months, Math.min(date, last))).toISOString().slice(0, 10);
}

/** Someone of their own: what the other tests booked on private accounts does not count here. */
async function person(browser: Browser, request: APIRequestContext, name: string) {
  const { context, page } = await joinByInvite(browser, request, name);
  await context.setExtraHTTPHeaders({ 'X-App-CSRF': '1', Origin: process.env.E2E_BASE_URL ?? 'http://localhost:8000' });
  const { id } = (await (await context.request.get('/api/v1/auth/me')).json()) as { id: number };
  return { id, page, request: context.request, leave: () => context.close() };
}

async function ok(response: Awaited<ReturnType<APIRequestContext['get']>>) {
  expect(response.ok(), await response.text()).toBe(true);
}

test('regular payments are found; taken over, they say what is free until payday', async ({ browser, request }) => {
  const { page, request: own, leave } = await person(browser, request, 'Erika');
  const { id } = await account(own);
  const [rent, salary] = [uniqueName('Hausverwaltung'), uniqueName('Arbeitgeber')];
  const three = [1, 2, 3];
  await readFile(page, id, dkbFile(newIban(), [
    ...three.map((months) => ({ day: monthsBefore(day(5), months), cents: -80000, payee: rent, purpose: 'Miete' })),
    ...three.map((months) => ({ day: monthsBefore(day(16), months), cents: 250000, payee: salary, purpose: 'Lohn und Gehalt' })),
  ].sort((a, b) => b.day.localeCompare(a.day)), { day: day(-1), cents: 150000 }));
  await expect(sheet(page).getByText('6 neue Buchungen', { exact: true })).toBeVisible();
  // Shared accounts of other tests stay out of it
  await ok(await own.patch('/api/v1/outlook/settings', { data: { everyday_accounts: [id] } }));

  await page.goto('/fixed');
  await page.getByRole('button', { name: /regelmäßige Zahlungen gefunden/ }).click();
  await expect(sheet(page).getByRole('group', { name: rent })).toBeVisible();
  await sheet(page).getByRole('group', { name: salary }).getByRole('button', { name: 'Übernehmen' }).click();
  await expect(sheet(page).getByRole('group', { name: salary })).toHaveCount(0);

  // Not a contract, or is it: a tap brings the question back
  await sheet(page).getByRole('group', { name: rent }).getByRole('button', { name: 'Kein Vertrag' }).click();
  await expect(sheet(page).getByRole('group', { name: rent })).toHaveCount(0);
  await page.getByRole('button', { name: 'Rückgängig' }).click();
  await sheet(page).getByRole('group', { name: rent }).getByRole('button', { name: 'Übernehmen' }).click();
  await expect(row(page, rent)).toContainText('800 €');

  // 1,500 on the account, the rent still to come: the salary is what it lasts until
  await page.goto('/');
  const card = section(page, 'Frei bis zum Gehalt');
  await expect(card).toContainText('700€');
  await expect(section(page, 'Kommt bis zum Gehalt').getByRole('listitem')).toHaveCount(2);
  await expect(row(page, rent)).toContainText('−800 €');
  await card.getByRole('button', { name: 'So ist das gerechnet' }).click();
  await expect(sheet(page).getByText('700 € sind frei')).toBeVisible();
  await sheet(page).getByLabel('Puffer in Euro').fill('100');
  await sheet(page).getByRole('button', { name: 'Speichern' }).click();
  await expect(sheet(page)).toHaveCount(0);
  await expect(card).toContainText('600€');
  await leave();
});

test('a contract typed in says until when it can be cancelled, and is quiet once it is', async ({ browser, request }) => {
  const { page, request: own, leave } = await person(browser, request, 'Mika');
  await account(own, { balance_cents: 200_000 });
  const name = uniqueName('Fitnessstudio');
  await page.goto('/fixed');
  await page.getByRole('button', { name: 'Hinzufügen' }).click();
  const form = sheet(page);
  await form.getByLabel('Name', { exact: true }).fill(name);
  await form.getByLabel('Betrag in Euro').fill('39,90');
  await form.getByLabel('Nächstes Mal am').fill(day(5));
  await form.getByText('Mehr', { exact: true }).click();
  await form.getByLabel('Läuft mindestens bis').fill(day(40));
  await form.getByLabel('Kündigungsfrist').fill('1');
  await form.getByLabel('Danach').selectOption({ label: 'Verlängert sich um 12 Monate' });
  await form.getByRole('button', { name: 'Speichern' }).click();
  await expect(page.getByText('Eingetragen', { exact: true })).toBeVisible();
  await expect(row(page, name)).toContainText('40 €');

  await page.goto('/');
  const decide = section(page, 'Bald entscheiden');
  const notice = decide.getByRole('link', { name });
  // More than a year later: with the year
  await expect(notice).toContainText(/kündigen, sonst läuft der Vertrag bis zum \d+\. \S+ \d{4}$/);
  await notice.click();
  await sheet(page).getByRole('button', { name: 'Gekündigt', exact: true }).click();
  await expect(sheet(page).getByLabel('Letzter Tag')).toHaveValue(day(40));
  await sheet(page).getByRole('button', { name: 'Speichern' }).click();
  await expect(page.getByText('Gekündigt eingetragen')).toBeVisible();
  await expect(sheet(page).getByRole('button', { name: 'Doch nicht gekündigt' })).toBeVisible();
  await page.goto('/');
  await expect(page.getByRole('heading', { level: 1 })).toBeVisible();
  await expect(page.getByText('Notgroschen', { exact: true })).toBeVisible();
  await expect(notice).toHaveCount(0);
  await leave();
});

test('three steps lead to the number, one at a time', async ({ browser, request }) => {
  const { page, request: own, leave } = await person(browser, request, 'Toni');
  await page.goto('/');
  const steps = page.getByRole('region', { name: /Schritte? bis zu deiner Zahl|dann stimmt die Zahl/ });
  await expect(steps.getByRole('listitem').filter({ hasText: 'Girokonto anlegen' })).toHaveAttribute('aria-current', 'step');
  await expect(page.getByText('Notgroschen', { exact: true })).toHaveCount(0);
  await steps.getByRole('link', { name: 'Konto anlegen' }).click();
  await sheet(page).getByLabel('Name', { exact: true }).fill(uniqueName('Girokonto'));
  await sheet(page).getByRole('button', { name: 'Speichern' }).click();
  await expect(sheet(page).getByRole('radio', { name: 'Privat' })).toBeChecked();

  // Without a balance the sheet of the account asks for it at once
  await page.goto('/');
  await steps.getByRole('link', { name: 'Stand eintragen' }).click();
  await sheet(page).getByLabel('Wie viel ist heute drauf?').fill('900');
  await sheet(page).getByRole('button', { name: 'Speichern' }).click();
  await expect(sheet(page)).toContainText('900,00 €');

  await page.goto('/');
  await expect(page.getByRole('main')).toContainText('900€');
  await expect(steps.getByRole('listitem').filter({ hasText: 'Fixkosten und Gehalt' })).toHaveAttribute('aria-current', 'step');
  await steps.getByRole('button', { name: /^Was sehen die anderen/ }).click();
  await expect(sheet(page)).toContainText('Privat');
  await leave();
});

test('a payment that comes once is taken off what is free, and is over once it is booked', async ({ browser, request }) => {
  const { page, request: own, leave } = await person(browser, request, 'Noa');
  const { id } = await account(own, { balance_cents: 200000 });
  await ok(await own.patch('/api/v1/outlook/settings', { data: { everyday_accounts: [id] } }));
  await ok(await own.post('/api/v1/contracts', { data: { account_id: id, name: uniqueName('Gehalt'), amount_cents: 250000, every_months: 1, due_on: day(20), is_payday: true } }));
  const name = uniqueName('Waschmaschine');
  await page.goto('/fixed');
  await page.getByRole('button', { name: 'Hinzufügen' }).click();
  await sheet(page).getByLabel('Name', { exact: true }).fill(name);
  await sheet(page).getByLabel('Betrag in Euro').fill('600');
  await sheet(page).getByLabel('Wie oft').selectOption({ label: 'nur einmal' });
  await sheet(page).getByLabel('Am', { exact: true }).fill(day(3));
  await sheet(page).getByRole('button', { name: 'Speichern' }).click();
  await expect(section(page, 'Einmal geplant').getByRole('listitem').filter({ hasText: name })).toContainText('−600 €');

  await page.goto('/');
  await expect(section(page, 'Frei bis zum Gehalt')).toContainText('1.400€');
  await expect(row(page, name)).toContainText('−600 €');
  await ok(await own.post('/api/v1/bookings', { data: { account_id: id, booked_on: day(0), amount_cents: -59900, counterparty: name } }));
  await page.goto('/fixed');
  await expect(section(page, 'Einmal geplant')).toHaveCount(0);
  await page.getByText('Beendet (1)').click();
  await expect(row(page, name)).toContainText('Gebucht am');
  await leave();
});

test('a booking becomes a contract, and the month leads to its bookings', async ({ browser, request }) => {
  const { page, request: own, leave } = await person(browser, request, 'Robin');
  const { id } = await account(own);
  const [phone, market] = [uniqueName('Mobilfunk'), uniqueName('REWE Markt')];
  for (const [counterparty, cents] of [[phone, -1999], [market, -250000]] as const) {
    await ok(await own.post('/api/v1/bookings', { data: { account_id: id, booked_on: day(0), amount_cents: cents, counterparty } }));
  }
  await page.goto('/bookings');
  await section(page, / bis heute$/).getByRole('button', { name: /^Lebensmittel/ }).click();
  const list = section(page, 'Heute');
  await expect(list.getByRole('listitem').filter({ hasText: market })).toBeVisible();
  await expect(list.getByRole('listitem').filter({ hasText: phone })).toHaveCount(0);

  await page.goto(`/bookings?account=${id}`);
  await list.getByRole('listitem').filter({ hasText: phone }).getByRole('button').click();
  await sheet(page).getByRole('button', { name: 'Das kommt regelmäßig' }).click();
  await expect(sheet(page).getByLabel('Name', { exact: true })).toHaveValue(phone);
  await expect(sheet(page).getByLabel('Betrag in Euro')).toHaveValue('19,99');
  await sheet(page).getByRole('button', { name: 'Speichern' }).click();
  await sheet(page).getByRole('link', { name: 'Zum Vertrag' }).click();
  await expect(sheet(page).getByText('19,99 € im Monat', { exact: true })).toBeVisible();
  await expect(sheet(page)).toContainText('−19,99 €');
  await leave();
});

test('two people share the costs by income without telling each other what they earn', async ({ page, request, browser }) => {
  const other = await person(browser, request, 'Jonas');
  const { id: me } = (await (await request.get('/api/v1/auth/me')).json()) as { id: number };
  const { id } = await account(request, { visibility: 'shared' });
  const name = uniqueName('Miete');
  await ok(await request.post('/api/v1/contracts', { data: { account_id: id, name, amount_cents: -100000, every_months: 1, due_on: day(5) } }));
  await ok(await request.put('/api/v1/split', { data: { method: 'income', extra_cents: 0, members: [me, other.id] } }));

  const says = async (who: Page, income: string) => {
    await who.goto('/fixed');
    await section(who, 'Wer trägt was').getByRole('button', { name: 'Ändern' }).click();
    await expect(sheet(who)).toContainText(name);
    await sheet(who).getByLabel('Dein Einkommen im Monat, netto in Euro').fill(income);
    await sheet(who).getByRole('button', { name: 'Speichern' }).click();
    await expect(sheet(who)).toHaveCount(0);
  };
  await says(page, '3.000');
  await expect(section(page, 'Wer trägt was')).toContainText('Es fehlt noch das Einkommen von Jonas.');
  await says(other.page, '2.000');
  const shares = section(other.page, 'Wer trägt was').getByRole('listitem');
  await expect(shares).toHaveCount(2);
  await expect(shares.filter({ hasText: 'Jonas' })).toContainText('40 %');
  const answer = await (await other.request.get('/api/v1/split')).text();
  expect(answer).toContain('200000');
  expect(answer).not.toContain('300000');

  await other.page.goto('/fixed?open=split');
  await sheet(other.page).getByRole('radio', { name: 'Halb und halb' }).click();
  await sheet(other.page).getByRole('button', { name: 'Speichern' }).click();
  await expect(shares.filter({ hasText: 'Jonas' })).toContainText('50 %');
  await other.leave();
});
