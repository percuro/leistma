import { expect, request as newRequest, test } from '@playwright/test';
import { axeViolations, confirmDialog, openSetting, uniqueName } from './helpers';

test('a key for another app reads the overview and nothing else, and nothing after it is revoked', async ({ page, baseURL }) => {
  const label = uniqueName('Startseite');
  await page.goto('/profile');
  const section = await openSetting(page, 'Schlüssel für andere Apps');
  await section.getByRole('button', { name: 'Neuen Schlüssel erstellen' }).click();
  await section.getByLabel('Wofür?').fill(label);
  await section.getByRole('button', { name: 'Schlüssel erstellen' }).click();
  const field = section.getByLabel('Der neue Schlüssel');
  await expect(field).toHaveValue(/^ak_/);
  expect(await axeViolations(page, 'profile with a new key')).toEqual([]);
  const key = await field.inputValue();

  // Another app: no cookie, no CSRF header
  const otherApp = await newRequest.newContext({ baseURL, storageState: { cookies: [], origins: [] }, extraHTTPHeaders: {} });
  const read = (path: string) => otherApp.get(`/api/v1/${path}`, { headers: { Authorization: `Bearer ${key}` } });
  expect((await read('overview/today')).status()).toBe(200);
  // Nothing else opens to a key, not even who it belongs to
  expect((await read('auth/me')).status()).toBe(403);

  await section.getByRole('button', { name: 'Fertig' }).click();
  // The list learns of the use when it is loaded again; the sheet stays open
  await page.reload();
  const row = section.getByRole('listitem').filter({ hasText: label });
  await expect(row).toContainText('zuletzt benutzt am');
  await row.getByRole('button', { name: 'Widerrufen' }).click();
  await confirmDialog(page, 'Widerrufen');
  await expect(row).toHaveCount(0);
  expect((await read('overview/today')).status()).toBe(401);
  await otherApp.dispose();
});
