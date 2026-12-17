import { expect, type Locator, type Page } from '@playwright/test';
import { openMobileMenu, type StatusFilter } from '../common';


export class MijnZakenPage {
  readonly caseCards: Locator;
  readonly loadedMessage: Locator;
  readonly errorMessage: Locator;
  readonly filterButton: Locator;
  readonly showResultsButton: Locator;

  constructor(
    private readonly page: Page,
    private readonly isMobile: boolean
  ) {
    this.caseCards = page.getByRole('link', { name: 'Bekijk zaak' });
    this.loadedMessage = page.getByText('Gegevens zijn geladen.');
    this.errorMessage = page.locator('#any-error');
    this.filterButton = isMobile
      ? page.getByRole('button', { name: 'Filters' })
      : page.getByRole('button', { name: 'Status' });
    this.showResultsButton = page.getByRole('button', {
      name: 'Toon resultaten',
    });
  }

  /** The heading with the number of cases, e.g. "Mijn zaken (3)". */
  heading(count: number): Locator {
    return this.page.getByText(`Mijn zaken (${count})`);
  }

  /** A case on the page, found by its case number. */
  zaak(zaaknummer: string): Locator {
    return this.page.getByText(zaaknummer);
  }

  /** Navigates to "Mijn zaken" via the menu, like a user would. */
  async open() {
    await openMobileMenu(this.page, this.isMobile);
    await this.page.getByRole('link', { name: 'Mijn zaken' }).click();
    await expect(this.page).toHaveURL('/cases/');
  }

  /**
   * Opens the status filter and selects `filterOption`.
   */
  async selectStatusFilter(filterOption: StatusFilter) {
    await expect(this.loadedMessage).toBeAttached();

    const option = this.page.getByText(filterOption, { exact: true });

    await expect(async () => {
      if (!(await option.isVisible())) {
        await this.filterButton.click();
      }
      await expect(option).toBeVisible({ timeout: 2_000 });
    }).toPass({ timeout: 15_000 });

    await option.click();
    await this.showResultsButton.click();
  }
}
