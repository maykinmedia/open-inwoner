import {
  expect,
  test,
  testUsers,
  type StatusFilter,
  type TestUser,
  loginWithDigiD,
} from './common';
import { MijnZakenPage } from './pages/mijn-zaken-page';

test.describe.configure({ mode: 'parallel' });
const STATUS_FILTERS: StatusFilter[] = [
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

const scenarios = Object.values(testUsers).flatMap((user: TestUser) => [
  { name: user.label, user, vestiging: undefined },
  ...Object.keys(user.vestigingen ?? {}).map((vestiging) => ({
    name: `${user.username} met vestiging ${vestiging}`,
    user,
    vestiging,
  })),
]);

for (const { name, user, vestiging } of scenarios) {
  test.describe(name, () => {
    test.use({ user, vestiging });

    test('toont alle verwachte zaken zonder filter', async ({
      loggedInPage: page,
      expectedCases,
      isMobile,
    }) => {
      const mijnZaken = new MijnZakenPage(page, isMobile);
      const allExpected = Object.values(expectedCases).flat();
      await mijnZaken.open();

      await expect(mijnZaken.heading(allExpected.length)).toBeVisible();
      await expect(mijnZaken.caseCards).toHaveCount(allExpected.length);

      for (const zaaknummer of allCases) {
        const zaak = mijnZaken.zaak(zaaknummer);
        if (allExpected.includes(zaaknummer)) {
          await expect(zaak).toBeVisible();
        } else {
          await expect(zaak).toHaveCount(0);
        }
      }
    });

    for (const filterOption of STATUS_FILTERS) {
      test(`filter "${filterOption}" toont alleen de verwachte zaken`, async ({
        loggedInPage: page,
        expectedCases,
        isMobile,
      }) => {
        const mijnZaken = new MijnZakenPage(page, isMobile);
        const expected = expectedCases[filterOption];
        await mijnZaken.open();
        await mijnZaken.selectStatusFilter(filterOption);

        await expect(mijnZaken.caseCards).toHaveCount(expected.length);
        await expect(mijnZaken.heading(expected.length)).toBeVisible();

        for (const zaaknummer of allCases) {
          const zaak = mijnZaken.zaak(zaaknummer);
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
  const mijnZaken = new MijnZakenPage(page, isMobile);
  await loginWithDigiD(page, 'bsn', 'bsn');
  await page.route('**/content/**', async (route) => {
    await route.fulfill({
      status: 500,
      contentType: 'text/html',
      body: '<p> er ging iets mis </p>',
    });
  });
  const responsePromise = page.waitForResponse('**/content/**');
  await mijnZaken.open();
  const response = await responsePromise;
  expect(response.status()).toBe(500);
  await expect(mijnZaken.errorMessage).toBeVisible();
  await expect(mijnZaken.errorMessage).toHaveText(
    'We konden geen zaken ophalen. Probeer het later opnieuw.'
  );
});
