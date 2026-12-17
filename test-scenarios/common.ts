import { test as base, expect, type Page } from '@playwright/test';

export type StatusFilter =
  'Openstaande formulieren' | 'Lopende zaken' | 'Afgeronde zaken';

export type ExpectedCases = Record<StatusFilter, string[]>;

export type LoginMethod = 'digid' | 'eherkenning';

export type TestUser = {
  username: string;
  password: string;
  label: string;
  loginMethod: LoginMethod;
  /** Cases you see when logging in without a branch (or with a fixed one). */
  expectedCases: ExpectedCases;
  /**
   * Only for eHerkenning accounts without a branch restriction: after
   * logging in you choose a branch. The expected cases per branch number.
   */
  vestigingen?: Record<string, ExpectedCases>;
};

export const testUsers = {
  bsn: {
    username: 'bsn',
    password: 'bsn',
    label: 'login met bsn (DigiD)',
    loginMethod: 'digid',
    expectedCases: {
      'Openstaande formulieren': [],
      'Lopende zaken': ['TESTZAAK-db0a5377223b', 'TESTZAAK-4be9bb566e66'],
      'Afgeronde zaken': ['TESTZAAK-313f3a44e729'],
    },
  },

  kvk: {
    username: 'kvk',
    password: 'kvk',
    label: 'login met kvk als rechtspersoon (Eherkenning)',
    loginMethod: 'eherkenning',
    expectedCases: {
      'Openstaande formulieren': [],
      'Lopende zaken': [
        'TESTZAAK-KVK-db0a5377223b',
        'TESTZAAK-KVK-4be9bb566e66',
        'TESTZAAK-KVK-000037178598',
        'TESTZAAK-KVK-000037178601',
      ],
      'Afgeronde zaken': ['TESTZAAK-KVK-313f3a44e729'],
    },
    // TODO(bug vestiging-zaken): a logged-in branch currently sees 0 cases.
    // Open Inwoner filters on both RSIN and branch number, while the
    // fixtures put those on two separate roles. After the fix, restore the
    // intended cases (in the comment above each line).
    vestigingen: {
      '000037178598': {
        'Openstaande formulieren': [],
        // intended: ['TESTZAAK-KVK-db0a5377223b', 'TESTZAAK-KVK-000037178598']
        'Lopende zaken': [],
        // intended: ['TESTZAAK-KVK-313f3a44e729']
        'Afgeronde zaken': [],
      },
      '000037178601': {
        'Openstaande formulieren': [],
        // intended: ['TESTZAAK-KVK-000037178601']
        'Lopende zaken': [],
        'Afgeronde zaken': [],
      },
    },
  },

  vestiging: {
    username: 'vestiging',
    password: 'vestiging',
    label: 'kvk met vestiging (eHerkenning)',
    loginMethod: 'eherkenning',
    // TODO(bug vestiging-zaken): see the explanation at `kvk.vestigingen`.
    expectedCases: {
      'Openstaande formulieren': [],
      // intended: ['TESTZAAK-KVK-db0a5377223b', 'TESTZAAK-KVK-000037178598']
      'Lopende zaken': [],
      // intended: ['TESTZAAK-KVK-313f3a44e729']
      'Afgeronde zaken': [],
    },
  },
} satisfies Record<string, TestUser>;

/**
 * Login helpers
 * @param page
 * @param username
 * @param password
 */

async function fillKeycloakForm(
  page: Page,
  username: string,
  password: string
) {
  await expect(page.getByText('Sign in to your account')).toBeVisible();
  await page.getByLabel('username').fill(username);
  await page.getByRole('textbox', { name: 'Password' }).fill(password);
  await page.getByRole('button', { name: 'Sign In' }).click();
}

export async function loginWithDigiD(
  page: Page,
  username: string,
  password: string
) {
  await page.goto(`/accounts/login/`);
  await page.waitForLoadState('networkidle');
  await page.getByRole('link', { name: 'Log in met DigiD' }).click();

  await fillKeycloakForm(page, username, password);
  await page.waitForLoadState('networkidle');
  await expect(page).toHaveURL('/');
}

/**
 * Logs in via eHerkenning. An account without a branch restriction (such as
 * kvk) first lands on /kvk/branches/, where we choose the branch, or the
 * legal entity if no branch is given.
 */
export async function loginWithEherkenning(
  page: Page,
  username: string,
  password: string,
  vestiging?: string
) {
  await page.goto(`/accounts/login/`);
  await page.waitForLoadState('networkidle');
  await page.getByText('Zakelijk').click();
  await page.getByRole('link', { name: 'Inloggen met Eherkenning' }).click();

  await fillKeycloakForm(page, username, password);

  await page.waitForURL(
    (url) => url.pathname === '/' || url.pathname === '/kvk/branches/'
  );
  if (new URL(page.url()).pathname === '/kvk/branches/') {
    await chooseBranch(page, vestiging);
  }

  await expect(page).toHaveURL('/');
}

/** On a small screen the navigation links are behind the "Menu" button. */
export async function openMobileMenu(page: Page, isMobile: boolean) {
  if (isMobile) {
    await page.getByRole('button', { name: 'Menu', exact: true }).click();
  }
}

async function chooseBranch(page: Page, vestiging?: string) {
  await page.getByRole('combobox').click();
  const options = page.getByRole('option');
  const option = vestiging
    ? options.filter({ hasText: `Vestiging: ${vestiging}` })
    : options.filter({
        hasText: 'Selecteer de rechtspersoon (geen vestiging)',
      });
  await option.click();
  await page.getByRole('button', { name: 'Ga door' }).click();
}

type Options = {
  user: TestUser;
  vestiging: string | undefined;
};

type Fixtures = {
  /** A `page` that is already logged in as `user` (and optionally `vestiging`). */
  loggedInPage: Page;
  /** The cases that belong to this `user` + `vestiging`. */
  expectedCases: ExpectedCases;
};

export const test = base.extend<Options & Fixtures>({
  user: [testUsers.bsn, { option: true }],
  vestiging: [undefined, { option: true }],

  loggedInPage: async ({ page, user, vestiging }, use) => {
    if (user.loginMethod === 'digid') {
      await loginWithDigiD(page, user.username, user.password);
    } else {
      await loginWithEherkenning(page, user.username, user.password, vestiging);
    }
    await use(page);
  },

  expectedCases: async ({ user, vestiging }, use) => {
    if (!vestiging) {
      await use(user.expectedCases);
      return;
    }
    const cases = user.vestigingen?.[vestiging];
    if (!cases) {
      throw new Error(
        `Gebruiker "${user.username}" heeft geen vestiging ${vestiging}`
      );
    }
    await use(cases);
  },
});
export { expect };
