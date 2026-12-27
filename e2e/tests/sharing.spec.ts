import { expect, request as newRequest, test, type APIRequestContext, type Page } from '@playwright/test';
import { account, day, dkbFile, newIban, readFile } from './bank';
import { axeViolations, closeSheet, confirmDialog, joinByInvite, openSetting, sheet, uniqueName } from './helpers';

// The stand-in for teilma (e2e/stubs/teilma.py); the instance reaches it under this address, people under another
const TEILMA = process.env.E2E_TEILMA ?? 'http://localhost:5611';
const FLAT = 'ak_e2e-shared-flat-000001';
const TRIP = 'ak_e2e-shared-trip-000002';

/** What of that title arrived in teilma, and for which group. */
async function arrived(title: string) {
  const teilma = await newRequest.newContext({ extraHTTPHeaders: {}, storageState: { cookies: [], origins: [] } });
  const answer = (await (await teilma.get(`${TEILMA}/_e2e/${encodeURIComponent(title)}`)).json()) as { group: string; body: object }[];
  await teilma.dispose();
  return answer;
}

/** One booking from the bank, and its sheet. */
async function openBooking(page: Page, request: APIRequestContext, payee: string, values = {}) {
  const { id } = await account(request, values);
  await readFile(page, id, dkbFile(newIban(), [{ day: day(-2), cents: -4210, payee, purpose: 'Karte 1234' }]));
  await sheet(page).getByRole('button', { name: 'Fertig' }).click();
  await page.goto(`/bookings?account=${id}`);
  const row = page.getByRole('listitem').filter({ hasText: payee }).filter({ hasText: /Noch nicht zugeordnet ·/ });
  await row.getByRole('button').click();
  await expect(sheet(page).getByRole('heading', { name: 'Was die Bank schreibt' })).toBeVisible();
  return { id, row };
}

async function connect(page: Page, key: string) {
  await sheet(page).getByLabel('Schlüssel aus teilma').fill(key);
  await sheet(page).getByRole('button', { name: 'Verbinden' }).click();
}

/** No group is connected, whatever the test before left. */
async function startOver(request: APIRequestContext) {
  const { groups } = (await (await request.get('/api/v1/sharing')).json()) as { groups: { id: number }[] };
  for (const { id } of groups) expect((await request.delete(`/api/v1/sharing/groups/${id}`)).status()).toBe(204);
}

test.beforeEach(({ request }) => startOver(request));

test('a booking goes to teilma: from the first key to what the others see', async ({ page, request }) => {
  const [payee, words] = [uniqueName('Ziegenhof'), uniqueName('Großeinkauf')];
  await openBooking(page, request, payee);
  await sheet(page).getByRole('button', { name: 'In teilma teilen' }).click();
  await expect(sheet(page)).toContainText('Verbinde zuerst eine deiner Gruppen');
  await sheet(page).getByRole('link', { name: 'Zum Profil' }).click();

  // A key for something else is refused, with the reason
  await connect(page, 'ak_e2e-shared-balance-003');
  await expect(sheet(page).getByRole('alert')).toContainText('Dieser Schlüssel ist für etwas anderes.');
  await connect(page, 'ak_e2e-shared-nobody-0009');
  await expect(sheet(page).getByRole('alert')).toContainText('teilma nimmt diesen Schlüssel nicht an.');
  await connect(page, FLAT);
  await expect(sheet(page).getByRole('listitem').filter({ hasText: 'WG Lindengasse' })).toContainText('bezahlt hat dort Erika');
  expect(await axeViolations(page, 'profile with a group in teilma')).toEqual([]);

  await page.goto('/bookings');
  const row = page.getByRole('listitem').filter({ hasText: payee }).filter({ hasText: /Noch nicht zugeordnet ·/ });
  await row.getByRole('button').click();
  await sheet(page).getByRole('button', { name: 'In teilma teilen' }).click();
  const field = sheet(page).getByLabel('Was die anderen lesen');
  await expect(field).toHaveValue(payee);
  await expect(sheet(page)).toContainText('Dort steht dann, dass Erika bezahlt hat');
  expect(await axeViolations(page, 'sharing a booking')).toEqual([]);
  await field.fill(words);
  await sheet(page).getByRole('button', { name: 'Teilen', exact: true }).click();
  await expect(sheet(page)).toContainText(`als „${words}“ in „WG Lindengasse“ geteilt. Dein Anteil war dabei 21,05\u00a0€.`);
  await expect(sheet(page).getByRole('link', { name: 'In teilma ansehen' })).toHaveAttribute('href', /^https:\/\/split\.example\.org\/g\/3\/entries\/\d+\?via=provider$/);
  expect(await axeViolations(page, 'a booking that is shared')).toEqual([]);

  // Exactly these four, not the payee, the purpose or the account
  expect(await arrived(words)).toEqual([{ group: 'WG Lindengasse', body: { title: words, date: day(-2), amount_cents: 4210, currency: 'EUR' } }]);
  expect(await arrived(payee)).toEqual([]);

  await closeSheet(page);
  await expect(row).toContainText('· geteilt');
  // A second time only on purpose
  await row.getByRole('button').click();
  await sheet(page).getByRole('button', { name: 'Noch einmal teilen' }).click();
  await expect(sheet(page)).toContainText('steht sie in teilma zweimal');
  await sheet(page).getByRole('button', { name: 'Abbrechen' }).click();
  expect(await arrived(words)).toHaveLength(1);
});

test('the answer gets lost: sent once more, it is in teilma only once', async ({ page, request }) => {
  const words = uniqueName('Funkloch');
  expect((await request.post('/api/v1/sharing/groups', { data: { key: FLAT } })).status()).toBe(201);
  expect((await request.post('/api/v1/sharing/groups', { data: { key: TRIP } })).status()).toBe(201);
  await openBooking(page, request, words);
  await sheet(page).getByRole('button', { name: 'In teilma teilen' }).click();
  await sheet(page).getByLabel('Gruppe').selectOption('Schweden');
  await sheet(page).getByRole('button', { name: 'Teilen', exact: true }).click();
  await expect(sheet(page)).toContainText('teilma hat nicht geantwortet.');
  // Closing the page loses nothing
  await page.reload();
  await page.getByRole('listitem').filter({ hasText: words }).filter({ hasText: '· geteilt' }).getByRole('button').click();
  await sheet(page).getByRole('button', { name: 'Noch einmal senden' }).click();
  // 463,10 kronor, half of them, in the currency of the group
  await expect(sheet(page)).toContainText(/Dein Anteil war dabei .*231,55/);
  expect(await arrived(words)).toHaveLength(1);
});

test('others who read the account see who shared it, not what it is called there', async ({ browser, page, request }) => {
  const [payee, words] = [uniqueName('Dinkelhof'), uniqueName('Überraschung')];
  expect((await request.post('/api/v1/sharing/groups', { data: { key: FLAT } })).status()).toBe(201);
  const { id } = await openBooking(page, request, payee, { visibility: 'shared' });
  await sheet(page).getByRole('button', { name: 'In teilma teilen' }).click();
  await sheet(page).getByLabel('Was die anderen lesen').fill(words);
  await sheet(page).getByRole('button', { name: 'Teilen', exact: true }).click();
  await expect(sheet(page)).toContainText(words);

  const sam = await joinByInvite(browser, request, 'Sam');
  await sam.page.goto(`/bookings?account=${id}`);
  await sam.page.getByRole('listitem').filter({ hasText: payee }).filter({ hasText: '· geteilt' }).getByRole('button').click();
  await expect(sheet(sam.page)).toContainText(/hat das am .* geteilt\./);
  await expect(sheet(sam.page)).not.toContainText(words);
  await expect(sheet(sam.page).getByRole('button', { name: /teilen|senden/ })).toHaveCount(0);
  await sam.context.close();

  // Without the connection everything that was shared stays named
  await page.goto('/profile');
  const settings = await openSetting(page, 'Teilen mit teilma');
  await settings.getByRole('button', { name: 'Gruppe WG Lindengasse entfernen' }).click();
  await confirmDialog(page, 'Entfernen');
  await expect(settings.getByLabel('Schlüssel aus teilma')).toBeVisible();
  await closeSheet(page);
  await expect(page.getByRole('button', { name: /Teilen mit teilma/ })).toContainText('Noch nicht verbunden');
});
