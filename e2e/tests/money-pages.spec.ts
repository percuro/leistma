import { expect, test, type APIRequestContext, type Page } from '@playwright/test';
import { account, day, dkbFile, newIban, readFile } from './bank';
import { axeViolations, sheet } from './helpers';

/** An account with a file and a question; the pages and sheets about money that show them. */
async function moneyPages(page: Page, request: APIRequestContext) {
  const { id } = await account(request, { visibility: 'shared' });
  await readFile(page, id, dkbFile(newIban(), [{ day: day(-3), cents: -1250, payee: 'Werkstatt am Eck' }, { day: day(-40), cents: -4000, payee: 'REWE' }], { day: day(-1), cents: 5000 }));
  await expect(sheet(page).getByText('2 neue Buchungen', { exact: true })).toBeVisible();
  const [file] = (await (await request.get('/api/v1/imports')).json()) as { id: number }[];
  // Payments that look like a contract, and one contract that wants a decision
  for (const [days, cents] of [[-2, -4990], [-32, -4990], [-62, -4990]]) {
    const response = await request.post('/api/v1/bookings', { data: { account_id: id, booked_on: day(days), amount_cents: cents, counterparty: 'Stromwerk' } });
    expect(response.status(), await response.text()).toBe(201);
  }
  const contract = await request.post('/api/v1/contracts', {
    data: { account_id: id, name: 'Hausrat', amount_cents: -12000, every_months: 12, due_on: day(20), term_ends_on: day(40), notice_count: 1, renews_months: 12 },
  });
  expect(contract.status(), await contract.text()).toBe(201);
  const { id: contractId } = (await contract.json()) as { id: number };
  return [
    '/', '/?open=free', '/?open=emergency', '/fixed',
    ...['new', 'suggestions', 'split', `contract-${contractId}`].map((name) => `/fixed?open=${name}`),
    '/bookings', '/wealth', '/wealth?open=new', `/wealth?open=account-${id}`, `/wealth?open=edit-${id}`,
    ...['file', 'new', 'filter', 'imports', `import-${file.id}`, 'categories', 'rules'].map((name) => `/bookings?open=${name}`),
  ];
}

async function openMoney(page: Page, path: string) {
  await page.goto(path);
  await expect(page.getByRole('heading', { level: 1 })).toBeVisible();
  if (path.includes('open=')) await expect(sheet(page)).toBeVisible();
  await page.waitForLoadState('networkidle');
}

for (const scheme of ['light', 'dark'] as const) {
  test(`pages and sheets about money without violations in the ${scheme} scheme`, async ({ page, request }) => {
    test.setTimeout(120_000);
    await page.emulateMedia({ colorScheme: scheme, reducedMotion: 'reduce' });
    const found: string[] = [];
    for (const path of await moneyPages(page, request)) {
      await openMoney(page, path);
      found.push(...(await axeViolations(page, path)));
    }
    expect(found).toEqual([]);
  });
}

test('no page or sheet about money is wider than 320 px', async ({ page, request }) => {
  test.setTimeout(90_000);
  const paths = await moneyPages(page, request);
  await page.setViewportSize({ width: 320, height: 640 });
  for (const path of paths) {
    await openMoney(page, path);
    const wide = await page.evaluate(() =>
      [document.documentElement, document.querySelector('dialog.sheet .panel')].map((element) => (element ? element.scrollWidth - element.clientWidth : 0)));
    expect(Math.max(...wide), path).toBeLessThanOrEqual(0);
  }
});
