import { expect, test, type Page } from '@playwright/test';
import { account, day } from './bank';
import { confirmDialog, joinByInvite, sheet, uniqueName } from './helpers';

const row = (page: Page, name: string) => page.getByRole('main').getByRole('listitem').filter({ hasText: name });

test('a new account is private; who else sees it is decided afterwards', async ({ page, request, browser }) => {
  const other = await joinByInvite(browser, request, 'Jonas');
  const name = uniqueName('Haushaltskonto');
  await page.goto('/wealth');
  await page.getByRole('button', { name: 'Konto anlegen' }).click();
  const form = sheet(page);
  await form.getByRole('button', { name: 'Erspartes' }).click();
  await expect(form.getByText('Tagesgeld, Festgeld, Sparkonto')).toBeVisible();
  await form.getByLabel('Name').fill(name);
  await form.getByLabel('Wie viel ist heute drauf?').fill('1.234,56');
  await form.getByRole('button', { name: 'Speichern' }).click();

  // The sheet of the account opens at once, with the question who sees it
  await expect(form.getByText(name, { exact: true })).toBeVisible();
  await expect(form.getByRole('radio', { name: 'Privat' })).toBeChecked();
  await other.page.goto('/wealth');
  await expect(other.page.getByRole('heading', { level: 1 })).toBeVisible();
  await expect(other.page.getByText('Private Konten von anderen siehst du nicht')).toBeVisible();
  await expect(row(other.page, name)).toHaveCount(0);

  // Only the balance: the amount, but no way to the bookings
  await form.getByRole('radio', { name: 'Nur Saldo' }).click();
  await expect(async () => {
    await other.page.reload();
    await expect(row(other.page, name)).toBeVisible({ timeout: 2000 });
  }).toPass();
  await expect(row(other.page, name)).toContainText('1.235 €');
  await row(other.page, name).getByRole('button').click();
  await expect(sheet(other.page)).toContainText('Der Saldo ist geteilt, die Buchungen nicht.');
  await expect(sheet(other.page).getByRole('button', { name: 'Stand eintragen' })).toHaveCount(0);
  await expect(sheet(other.page).getByRole('button', { name: 'Konto bearbeiten' })).toHaveCount(0);

  // Shared: the other one may type in a balance, but not decide about the account
  await form.getByRole('radio', { name: 'Gemeinsam' }).click();
  await expect(async () => {
    await other.page.reload();
    await expect(sheet(other.page).getByRole('button', { name: 'Stand eintragen' })).toBeVisible({ timeout: 2000 });
  }).toPass();
  await sheet(other.page).getByRole('button', { name: 'Stand eintragen' }).click();
  await sheet(other.page).getByLabel('Wie viel ist heute drauf?').fill('1300');
  await sheet(other.page).getByRole('button', { name: 'Speichern' }).click();
  await expect(sheet(other.page)).toContainText('1.300,00 €');
  await expect(sheet(other.page).getByRole('button', { name: 'Konto bearbeiten' })).toHaveCount(0);
  await other.context.close();
});

test('an amount that is none is said at the field', async ({ page }) => {
  await page.goto('/wealth?open=new');
  const field = sheet(page).getByLabel('Wie viel ist heute drauf?');
  await field.fill('viel');
  expect(await field.evaluate((input: HTMLInputElement) => input.validationMessage)).toContain('39,90');
  await field.fill('12,30');
  expect(await field.evaluate((input: HTMLInputElement) => input.validity.valid)).toBe(true);
});

test('a loan counts as a minus, and the months can be read as words', async ({ page, request }) => {
  const savings = await account(request, { kind: 'savings', balance_cents: 500000 });
  expect((await request.post(`/api/v1/accounts/${savings.id}/balances`, { data: { day: day(-70), amount_cents: 400000 } })).status()).toBeLessThan(300);
  const loan = uniqueName('Autokredit');
  await page.goto('/wealth?open=new');
  await sheet(page).getByRole('button', { name: 'Kredit', exact: true }).click();
  await sheet(page).getByLabel('Name').fill(loan);
  await sheet(page).getByLabel('Wie viel ist noch offen?').fill('7500');
  await sheet(page).getByRole('button', { name: 'Speichern' }).click();
  await sheet(page).getByRole('button', { name: 'Schließen' }).click();
  await expect(row(page, loan)).toContainText('−7.500 €');
  await page.getByText('Monat für Monat').click();
  await expect(page.getByRole('term').first()).toHaveText('Heute');
  await expect(page.getByRole('definition').first()).toContainText('€');
});

test('an account is closed, taken up again and deleted', async ({ page, request }) => {
  const { id, name } = await account(request, { balance_cents: 100 });
  await page.goto(`/wealth?open=edit-${id}`);
  await sheet(page).getByRole('button', { name: 'Archivieren' }).click();
  await expect(sheet(page)).toHaveCount(0);
  await page.getByText('Archiviert', { exact: true }).click();
  await row(page, name).getByRole('button').click();
  await sheet(page).getByRole('button', { name: 'Konto bearbeiten' }).click();
  await sheet(page).getByRole('button', { name: 'Wieder aufnehmen' }).click();
  await expect(sheet(page)).toHaveCount(0);
  await page.goto(`/wealth?open=edit-${id}`);
  await sheet(page).getByRole('button', { name: 'Konto löschen' }).click();
  await confirmDialog(page, 'Konto löschen');
  await expect(sheet(page)).toHaveCount(0);
  await expect(row(page, name)).toHaveCount(0);
});
