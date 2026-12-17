import { defineConfig, devices } from '@playwright/test';


const BASE_URL = 'http://localhost:9000';

/**
 * See https://playwright.dev/docs/test-configuration.
 */
export default defineConfig({
  testDir: './test-scenarios',
  /* Run tests in files in parallel */
  fullyParallel: true,
  /* Fail the build on CI if you accidentally left test.only in the source code. */
  forbidOnly: !!process.env.CI,
  /* Retry on CI only */
  retries: process.env.CI ? 2 : 0,
  /* Opt out of parallel tests on CI. Locally, limit the number of workers:
   * every test logs in via Keycloak, and too many simultaneous logins
   * overload the docker stack (Keycloak then rejects codes with
   * "invalid_grant: Code not valid", and the case list loads slowly). */
  workers: process.env.CI ? 1 : 4,
  /* Login via Keycloak + loading cases makes these tests slower than the
   * default 30s / 5s. */
  timeout: 60_000,
  expect: { timeout: 10_000 },
  /* Reporter to use. See https://playwright.dev/docs/test-reporters */
  reporter: process.env.CI ? 'gitHub' : 'list',
  /* Shared settings for all the projects below. See https://playwright.dev/docs/api/class-testoptions. */
  use: {
    /* Base URL to use in actions like `await page.goto('')`. */
    baseURL: BASE_URL,

 video: 'on',
    /* Collect trace when retrying the failed test. See https://playwright.dev/docs/trace-viewer */
    trace: 'on-first-retry',

    /* Elke test start met de cookiebanner al geaccepteerd. */
    storageState: {
      cookies: [
        {
          name: 'cookieBannerAccepted',
          value: 'true', // controleer in DevTools welke waarde jouw site echt zet
          domain: new URL(BASE_URL).hostname,
          path: '/',
          expires: -1,
          httpOnly: false,
          secure: false,
          sameSite: 'Lax',
        },
      ],
      origins: [],
    },
  },

  /* Configure projects for major browsers */
  projects: [
    {
      name: 'chromium',
      use: { ...devices['Desktop Chrome'] },
    },
    {
      name: 'Mobile Chrome',
      use: {
        ...devices['Pixel 7'],
      },
    },

    {
      name: 'firefox',
      use: { ...devices['Desktop Firefox'] },
    },
  ],


});
