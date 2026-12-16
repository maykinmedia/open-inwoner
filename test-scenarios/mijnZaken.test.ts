import { type Page } from '@playwright/test';
test.describe.configure({ mode: 'parallel' });
const base_url = 'http://localhost:9000';
import {
  expect,
  test,
  testUsers,
  type StatusFilter,
  type TestUser,
  loginWithDigiD,
  openMobileMenu,
} from './common';
const scenarios: { name: string; user: TestUser; vestiging?: string }[] = [
  { name: 'bsn (DigiD)', user: testUsers.bsn },
  { name: 'kvk als rechtspersoon', user: testUsers.kvk },
  {
    name: 'kvk met vestiging 000037178598',
    user: testUsers.kvk,
    vestiging: '000037178598',
  },
  {
    name: 'kvk met vestiging 000037178601',
    user: testUsers.kvk,
    vestiging: '000037178601',
  },
  { name: 'vestiging (eHerkenning)', user: testUsers.vestiging },
];

const statusFilters: StatusFilter[] = [
  'Openstaande formulieren',
  'Lopende zaken',
  'Afgeronde zaken',
];

const allCases = [
  ...new Set(
    Object.values(testUsers).flatMap((user: TestUser) => [
      ...Object.values(user.expectedCases).flat(),
      ...Object.values(user.vestigingen ?? {}).flatMap((cases) =>
        Object.values(cases).flat()
      ),
    ])
  ),
];

async function navigateMijnZaken(page: Page, isMobile: boolean) {
  await openMobileMenu(page, isMobile);
  await page.getByRole('link', { name: 'Mijn zaken' }).click();
  await expect(page).toHaveURL(`${base_url}/cases/`);
}

/**
 * Opens the status filter and selects `filterOption`.
 *
 * The case list (including the filter bar) is loaded afterwards via htmx, so
 * a click that comes too early gets lost. That is why we first wait until the
 * list has loaded, and then retry opening the filter until the option is
 * really visible.
 */
async function selectStatusFilter(
  page: Page,
  isMobile: boolean,
  filterOption: StatusFilter
) {
  await expect(page.getByText('Gegevens zijn geladen.')).toBeAttached();

  const openButton = isMobile
    ? page.getByRole('button', { name: 'Filters' })
    : page.getByRole('button', { name: 'Status' });
  const option = page.getByText(filterOption, { exact: true });

  await expect(async () => {
    if (!(await option.isVisible())) {
      await openButton.click();
    }
    await expect(option).toBeVisible({ timeout: 2_000 });
  }).toPass({ timeout: 15_000 });

  await option.click();
  await page.getByRole('button', { name: 'Toon resultaten' }).click();
}

for (const { name, user, vestiging } of scenarios) {
  test.describe(name, () => {
    test.use({ user, vestiging });

    test('toont alle verwachte zaken zonder filter', async ({
      loggedInPage: page,
      expectedCases,
      isMobile,
    }) => {
      const allExpected = Object.values(expectedCases).flat();
      await navigateMijnZaken(page, isMobile);

      const caseCards = page.getByRole('link', { name: 'Bekijk zaak' });
      await expect(
        page.getByText(`Mijn zaken (${allExpected.length})`)
      ).toBeVisible();
      await expect(caseCards).toHaveCount(allExpected.length);

      for (const zaaknummer of allCases) {
        const zaak = page.getByText(zaaknummer);
        if (allExpected.includes(zaaknummer)) {
          await expect(zaak).toBeVisible();
        } else {
          await expect(zaak).toHaveCount(0);
        }
      }
    });

    for (const filterOption of statusFilters) {
      test(`filter "${filterOption}" toont alleen de verwachte zaken`, async ({
        loggedInPage: page,
        expectedCases,
        isMobile,
      }) => {
        const expected = expectedCases[filterOption];
        await navigateMijnZaken(page, isMobile);

        const mijnZakenText = page.getByText(`Mijn zaken (${expected.length})`);
        await selectStatusFilter(page, isMobile, filterOption);

        const caseCards = page.getByRole('link', { name: 'Bekijk zaak' });
        await expect(caseCards).toHaveCount(expected.length);
        await expect(mijnZakenText).toBeVisible();

        for (const zaaknummer of allCases) {
          const zaak = page.getByText(zaaknummer);
          if (expected.includes(zaaknummer)) {
            await expect(zaak).toBeVisible();
          } else {
            await expect(zaak).toHaveCount(0);
          }
        }
      });
    }
  });
}

test('Mock 500 API request', async ({ page, isMobile }) => {
  await loginWithDigiD(page, 'bsn', 'bsn');
  await page.route('**/content/**', async (route) => {
    await route.fulfill({
      status: 500,
      contentType: 'text/html',
      body: '<p> er ging iets mis </p>',
    });
  });
  const responsePromise = page.waitForResponse('**/content/**');
  await navigateMijnZaken(page, isMobile);
  const response = await responsePromise;
  expect(response.status()).toBe(500);
  const errorMessage = page.locator('#any-error');
  await expect(errorMessage).toBeVisible();
  await expect(errorMessage).toHaveText(
    'We konden geen zaken ophalen. Probeer het later opnieuw.'
  );
});
