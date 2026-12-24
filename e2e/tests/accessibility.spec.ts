import { expect, test, type APIRequestContext, type Page } from '@playwright/test';
import { account, day, dkbFile, newIban, readFile } from './bank';
import { anonymousPage, APP_NAME, axeViolations, closeSheet, joinByInvite, openSetting, sheet } from './helpers';

// design.spec.ts scans every page as it loads; this covers what appears after a click, the
// administration, the pages without an account, the English interface and the change of page.

async function heading(page: Page) {
  await expect(page.getByRole('heading', { level: 1 })).toBeVisible();
  await page.waitForLoadState('networkidle');
}

/** The sheets of the profile that every instance has. */
const SETTINGS = ['name', 'language', 'appearance', 'notifications', 'keys', 'password', 'devices', 'log', 'data', 'delete'];

/** An account with a file and a question; the pages and sheets about money that show them. */
async function moneyPages(page: Page, request: APIRequestContext) {
  const { id } = await account(request, { visibility: 'shared' });
  await readFile(page, id, dkbFile(newIban(), [{ day: day(-3), cents: -1250, payee: 'Werkstatt am Eck' }, { day: day(-40), cents: -4000, payee: 'REWE' }], { day: day(-1), cents: 5000 }));
  await expect(sheet(page).getByText('2 neue Buchungen', { exact: true })).toBeVisible();
  const [file] = (await (await request.get('/api/v1/imports')).json()) as { id: number }[];
  return [
    '/', '/bookings', '/wealth', '/wealth?open=new', `/wealth?open=account-${id}`, `/wealth?open=edit-${id}`,
    ...['file', 'new', 'filter', 'imports', `import-${file.id}`, 'categories', 'rules'].map((name) => `/bookings?open=${name}`),
  ];
}

async function openMoney(page: Page, path: string) {
  await page.goto(path);
  await expect(page.getByRole('heading', { level: 1 })).toBeVisible();
  if (path.includes('open=')) await expect(sheet(page)).toBeVisible();
  await page.waitForLoadState('networkidle');
}

test('pages and sheets about money without violations, and none wider than 320 px', async ({ page, request }) => {
  test.setTimeout(150_000);
  await page.emulateMedia({ reducedMotion: 'reduce' });
  const paths = await moneyPages(page, request);
  const found: string[] = [];
  for (const colorScheme of ['light', 'dark'] as const) {
    await page.emulateMedia({ colorScheme });
    for (const path of paths) {
      await openMoney(page, path);
      found.push(...(await axeViolations(page, `${colorScheme} ${path}`)));
    }
  }
  expect(found).toEqual([]);

  await page.setViewportSize({ width: 320, height: 640 });
  for (const path of paths) {
    await openMoney(page, path);
    const wide = await page.evaluate(() =>
      [document.documentElement, document.querySelector('dialog.sheet .panel')].map((element) => (element ? element.scrollWidth - element.clientWidth : 0)));
    expect(Math.max(...wide), path).toBeLessThanOrEqual(0);
  }
});

for (const scheme of ['light', 'dark'] as const) {
  test(`administration, forms and dialogs without violations in the ${scheme} scheme`, async ({ browser, page, request }) => {
    // Some twenty scans
    test.setTimeout(150_000);
    await page.emulateMedia({ colorScheme: scheme, reducedMotion: 'reduce' });
    const found: string[] = [];
    // The sheets of the administration: a person with a new link, the invitation, the log
    const other = await joinByInvite(browser, request, 'Mika');
    await other.context.close();
    await page.goto('/admin');
    await heading(page);
    const person = await openSetting(page, new RegExp(`@${other.username} `));
    await person.getByRole('button', { name: 'Link zum Zurücksetzen' }).click();
    await expect(person.getByLabel('Link', { exact: true })).toBeVisible();
    found.push(...(await axeViolations(page, '/admin person')));
    await closeSheet(page);
    await openSetting(page, `Neues Passwort für @${other.username}`);
    found.push(...(await axeViolations(page, '/admin invitation')));
    for (const name of ['invite', 'log']) {
      await page.goto(`/admin?open=${name}`);
      await expect(sheet(page)).toBeVisible();
      await page.waitForLoadState('networkidle');
      found.push(...(await axeViolations(page, `/admin ${name}`)));
    }

    // Every setting of the profile, then the confirmation dialog before logging out
    for (const name of SETTINGS) {
      await page.goto(`/profile?open=${name}`);
      await expect(sheet(page)).toBeVisible();
      await page.waitForLoadState('networkidle');
      if (name === 'keys') await sheet(page).getByRole('button', { name: 'Neuen Schlüssel erstellen' }).click();
      found.push(...(await axeViolations(page, `/profile ${name}`)));
    }
    await page.goto('/profile');
    await page.getByRole('button', { name: 'Abmelden', exact: true }).click();
    const dialog = page.locator('dialog.dialog');
    await expect(dialog).toBeVisible();
    found.push(...(await axeViolations(page, 'confirmation dialog')));
    await dialog.getByRole('button', { name: 'Abbrechen' }).click();
    await expect(dialog).toBeHidden();
    expect(found).toEqual([]);
  });

  test(`pages without an account without violations in the ${scheme} scheme`, async ({ browser }) => {
    const { context, page } = await anonymousPage(browser);
    await page.emulateMedia({ colorScheme: scheme, reducedMotion: 'reduce' });
    const found: string[] = [];
    for (const path of ['/register', '/forgot-password', '/invite']) {
      await page.goto(path);
      await heading(page);
      found.push(...(await axeViolations(page, path)));
    }
    await context.close();
    expect(found).toEqual([]);
  });
}

test('the administration and the pages without an account fit 320 px', async ({ page, browser }) => {
  await page.setViewportSize({ width: 320, height: 640 });
  const overflow = (target: Page) =>
    target.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
  // The sheet scrolls by itself: its own width counts too
  const sheetOverflow = () => sheet(page).locator('.panel').evaluate((panel) => panel.scrollWidth - panel.clientWidth);
  for (const path of ['/admin', '/profile']) {
    await page.goto(path);
    await heading(page);
    expect(await overflow(page), path).toBeLessThanOrEqual(0);
  }
  for (const path of ['/admin?open=invite', '/admin?open=log', ...SETTINGS.map((name) => `/profile?open=${name}`)]) {
    await page.goto(path);
    await expect(sheet(page)).toBeVisible();
    await page.waitForLoadState('networkidle');
    expect(await sheetOverflow(), path).toBeLessThanOrEqual(0);
  }

  const { context, page: anonymous } = await anonymousPage(browser);
  await anonymous.setViewportSize({ width: 320, height: 640 });
  for (const path of ['/register', '/forgot-password', '/invite']) {
    await anonymous.goto(path);
    await heading(anonymous);
    expect(await overflow(anonymous), path).toBeLessThanOrEqual(0);
  }
  await context.close();
});

test('the English interface without violations', async ({ page, request }) => {
  expect((await request.patch('/api/v1/auth/me', { data: { locale: 'en' } })).status()).toBe(200);
  try {
    const found: string[] = [];
    for (const path of ['/', '/bookings', '/fixed', '/wealth', '/pension', '/profile', '/admin']) {
      await page.goto(path);
      await heading(page);
      await expect(page.locator('html')).toHaveAttribute('lang', 'en');
      found.push(...(await axeViolations(page, `en ${path}`)));
    }
    expect(found).toEqual([]);
  } finally {
    await request.patch('/api/v1/auth/me', { data: { locale: null } });
  }
});

test('after a change of page the focus is at the content and the page is announced', async ({ page }) => {
  await page.goto('/');
  await heading(page);
  // Not on the first load: the browser announces the page itself
  await expect(page.locator('#page-announcer')).toHaveText('');

  await page.getByRole('link', { name: 'Profil', exact: true }).click();
  await expect(page.getByRole('heading', { level: 1, name: 'Profil', exact: true })).toBeVisible();
  await expect(page.locator('main#content')).toBeFocused();
  await expect(page.locator('#page-announcer')).toHaveText('Profil');

  // A page loaded on first use (its own chunk) is announced too
  await page.getByRole('link', { name: 'Verwaltung der Instanz' }).click();
  await expect(page.locator('#page-announcer')).toHaveText('Verwaltung der Instanz');
  await expect(page.locator('main#content')).toBeFocused();
  // The next Tab goes to the first control of the page (there once the people are loaded), not back to the navigation
  await expect(page.getByRole('button', { name: 'Einladen' })).toBeVisible();
  await page.keyboard.press('Tab');
  expect(await page.evaluate(() => document.getElementById('content')?.contains(document.activeElement))).toBe(true);

  // Back to Today
  await page.getByRole('link', { name: APP_NAME }).click();
  await expect(page.locator('#page-announcer')).toHaveText('Heute');
});
