import { expect, test, type APIRequestContext, type Browser, type Page } from '@playwright/test';
import { account } from './bank';
import { axeViolations, closeSheet, confirmDialog, joinByInvite, sheet, uniqueName } from './helpers';

const PENSION = '/api/v1/pension';
const row = (page: Page, name: string | RegExp) => page.getByRole('main').getByRole('listitem').filter({ hasText: name });

/** Someone of their own: one projection a person, and the other tests see none of it. */
async function person(browser: Browser, request: APIRequestContext, name: string) {
  const { context, page } = await joinByInvite(browser, request, name);
  await context.setExtraHTTPHeaders({ 'X-App-CSRF': '1', Origin: process.env.E2E_BASE_URL ?? 'http://localhost:8000' });
  const { id, display_name: shown } = (await (await context.request.get('/api/v1/auth/me')).json()) as { id: number; display_name: string };
  return { id, shown, page, request: context.request, leave: () => context.close() };
}

async function ok(response: Awaited<ReturnType<APIRequestContext['get']>>) {
  expect(response.ok(), await response.text()).toBe(true);
}

const lastYear = new Date().getFullYear() - 1;

/** Born 40 years ago: far from any border of the law. */
async function typedIn(request: APIRequestContext) {
  await ok(await request.patch(`${PENSION}/profile`, { data: { born_on: `${lastYear - 39}-05-17`, need_cents: 240000 } }));
  await ok(await request.put(`${PENSION}/statements`, { data: { stated_on: `${lastYear}-12-31`, points: 220000, income_cents: 5400000 } }));
}

test('from an empty page to an answer: birthday, letter, need', async ({ browser, request }) => {
  const { page, leave } = await person(browser, request, 'Erika');
  await page.goto('/pension');
  await row(page, 'Dein Geburtstag').getByRole('button').click();
  await sheet(page).getByLabel('Geburtstag').fill(`${lastYear - 39}-05-17`);
  await sheet(page).getByLabel('Geburtsjahre der Kinder').fill(`${lastYear - 4}, ${lastYear - 7}`);
  await sheet(page).getByLabel('Die Kinderzulagen gehen an mich').check();
  await sheet(page).getByRole('button', { name: 'Speichern' }).click();
  await expect(sheet(page)).toHaveCount(0);
  await expect(row(page, 'Dein Geburtstag')).toContainText('erledigt');

  await row(page, 'Deine Renteninformation').getByRole('button').click();
  const letter = sheet(page);
  await expect(letter.getByLabel('Zeiten gespeichert bis')).toHaveValue(`${lastYear}-12-31`);
  await letter.getByLabel('Entgeltpunkte').fill('viel');
  await letter.getByLabel('Dein Einkommen im Jahr').fill('54.000');
  await letter.getByRole('button', { name: 'Speichern' }).click();
  expect(await letter.getByLabel('Entgeltpunkte').evaluate((input: HTMLInputElement) => input.validationMessage)).toContain('24,5123');
  await letter.getByLabel('Entgeltpunkte').fill('22,0512');
  await letter.getByLabel('Rente zur Regelaltersgrenze').fill('2.050');
  await letter.getByRole('button', { name: 'Speichern' }).click();
  await expect(page.getByText(/^Mit 67 sind es .* im Monat\.$/)).toBeVisible();

  await page.getByRole('button', { name: 'Bedarf eintragen' }).click();
  await sheet(page).getByLabel('Bedarf im Monat, in Euro').fill('2.400');
  await sheet(page).getByLabel('Eigenes Alter dazu').fill('61');
  await sheet(page).getByRole('button', { name: 'Speichern' }).click();
  // The age somebody asks for is the one that is answered
  await expect(page.getByText(/^Mit 61 fehlen .* im Monat\.$/)).toBeVisible();
  await page.getByRole('button', { name: /^Mit 70: / }).click();
  await expect(page.getByText(/^Mit 70 /).first()).toBeVisible();
  await expect(row(page, 'Gesetzliche Rente')).toContainText('Zuschlag');

  // The letter beside what was worked out here
  await row(page, 'Renteninformation').getByRole('button').click();
  await expect(sheet(page).getByRole('heading', { name: 'Gegenprobe' })).toBeVisible();
  await expect(sheet(page)).toContainText('22,0512 Punkte');
  await leave();
});

test('contracts and savings count, and go again', async ({ browser, request }) => {
  const { page, request: own, leave } = await person(browser, request, 'Mika');
  await typedIn(own);
  const { name: savings } = await account(own, { name: uniqueName('Tagesgeld'), kind: 'savings', balance_cents: 2000000 });
  await page.goto('/pension');
  await expect(row(page, 'Erspartes und private Renten')).toHaveCount(0);

  await row(page, 'Erspartes fürs Alter').getByRole('button').click();
  await sheet(page).getByLabel(savings).check();
  await sheet(page).getByLabel('So viel kommt im Monat dazu').fill('150');
  await sheet(page).getByRole('button', { name: 'Speichern' }).click();
  await expect(row(page, 'Erspartes fürs Alter')).toContainText(/dazu 150\s€ im Monat.*20\.000\s€/);
  await expect(row(page, 'Erspartes und private Renten')).toContainText('aufgebraucht bis 95');

  await page.getByRole('button', { name: 'Vertrag hinzufügen' }).click();
  const form = sheet(page);
  await form.getByLabel('Name').fill('Pensionskasse');
  await form.getByLabel('Betrag im Monat vor Steuer').fill('300');
  await form.getByRole('button', { name: 'Speichern' }).click();
  await expect(row(page, 'Pensionskasse')).toContainText(/Betriebsrente, ab 67, im Monat.*300\s€/);
  await expect(row(page, 'Betriebsrente und Pension')).toBeVisible();

  await row(page, 'Pensionskasse').getByRole('button').click();
  await sheet(page).getByRole('button', { name: 'Vertrag löschen' }).click();
  await confirmDialog(page, 'Vertrag löschen');
  await expect(row(page, 'Pensionskasse')).toHaveCount(0);
  await expect(row(page, 'Betriebsrente und Pension')).toHaveCount(0);
  await leave();
});

test('a change is tried out, counted in and taken out again', async ({ browser, request }) => {
  const { page, request: own, leave } = await person(browser, request, 'Robin');
  await typedIn(own);
  await page.goto('/pension');
  const pension = row(page, 'Gesetzliche Rente').locator('.amt');
  const before = await pension.textContent();
  await row(page, 'Kürzer arbeiten').getByRole('button').click();
  await sheet(page).getByLabel('So viele Monate').fill('120');
  await sheet(page).getByLabel('Einkommen in dieser Zeit').fill('40');
  await sheet(page).getByRole('button', { name: 'Speichern' }).click();
  // The result comes at once, and nothing else has changed yet
  await expect(sheet(page)).toContainText('10 Jahre mit 40 % Einkommen');
  await expect(sheet(page)).toContainText(/Arbeit bis 67−\d+/);
  expect(await pension.textContent()).toBe(before);

  // Ticked once the server has answered, so not check(), which looks right after the click
  await sheet(page).getByLabel('Einrechnen').click();
  await expect(page.getByText('Eingerechnet', { exact: true })).toBeVisible();
  await closeSheet(page);
  await expect(row(page, 'Kürzer arbeiten')).toContainText('eingerechnet');
  expect(await pension.textContent()).not.toBe(before);

  await row(page, 'Kürzer arbeiten').getByRole('button').click();
  await sheet(page).getByRole('button', { name: 'Löschen' }).click();
  await confirmDialog(page, 'Löschen');
  await expect(row(page, 'Kürzer arbeiten')).toContainText('durchrechnen');
  await expect(pension).toHaveText(before!);
  await leave();
});

test('nobody sees it until it is shared, and then only the result', async ({ browser, request }) => {
  const one = await person(browser, request, 'Alba');
  const two = await person(browser, request, 'Noel');
  await typedIn(one.request);
  await two.page.goto(`/pension?person=${one.id}`);
  await expect(two.page.getByText(`${one.shown} teilt die eigene Vorsorge gerade nicht mit dir.`)).toBeVisible();

  await one.page.goto('/pension');
  await row(one.page, 'Wer sieht das?').getByRole('button').click();
  await sheet(one.page).getByRole('radio', { name: 'Alle in eurem Haushalt' }).click();
  await expect(one.page.getByText('Gespeichert', { exact: true })).toBeVisible();

  await two.page.reload();
  await expect(two.page.getByText(/^Mit 67 /).first()).toBeVisible();
  await expect(two.page.getByText('Deine Vorsorge')).toHaveCount(0);
  await expect(two.page.getByText(/Punkte/)).toHaveCount(0);
  // Back to one's own, which is still empty
  await two.page.getByRole('group', { name: 'Person' }).getByRole('button', { name: two.shown, exact: true }).click();
  await expect(two.page.getByText('Dein Geburtstag')).toBeVisible();
  await one.leave();
  await two.leave();
});

for (const scheme of ['light', 'dark'] as const) {
  test(`the projection and its sheets without violations in the ${scheme} scheme, also on a narrow phone`, async ({ browser, request }) => {
    test.setTimeout(150_000);
    const { page, request: own, leave } = await person(browser, request, 'Kim');
    await page.emulateMedia({ colorScheme: scheme, reducedMotion: 'reduce' });
    await page.setViewportSize({ width: 320, height: 640 });
    const found: string[] = [];
    const scan = async (path: string) => {
      await page.goto(path);
      await expect(path.includes('open=') ? sheet(page) : page.getByRole('heading', { level: 1 })).toBeVisible();
      await page.waitForLoadState('networkidle');
      expect(await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth), path).toBeLessThanOrEqual(0);
      found.push(...(await axeViolations(page, path)));
    };
    await scan('/pension');
    await typedIn(own);
    // Five columns are the most there are
    await ok(await own.patch(`${PENSION}/profile`, { data: { wish_age: 61, insurance: 'private', premium_cents: 60000, children: [lastYear - 5] } }));
    await ok(await own.post(`${PENSION}/provisions`, { data: { name: 'Altersvorsorgedepot', kind: 'savings_plan', from_age: 67, capital_cents: 800000, monthly_cents: 10000 } }));
    const added = await own.post(`${PENSION}/scenarios`, { data: { kind: 'house', from_year: lastYear + 5, equity_cents: 1000000, relief_cents: 70000, is_active: true } });
    const { mine, scenarios } = (await added.json()) as { mine: { provisions: { id: number }[] }; scenarios: { id: number }[] };
    await scan('/pension');
    for (const open of ['you', 'letter', 'need', 'savings', 'assumptions', 'share', 'provision-new', `provision-${mine.provisions[0].id}`, 'scenario-parental_leave', 'scenario-house', `scenario-${scenarios[0].id}`]) {
      await scan(`/pension?open=${open}`);
    }
    expect(found).toEqual([]);
    await leave();
  });
}
