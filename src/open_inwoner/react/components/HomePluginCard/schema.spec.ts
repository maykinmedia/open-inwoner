import { describe, expect, it } from 'vitest';
import { HomePluginCardPropsSchema } from './schema';

const CARD_DATA = {
  title: 'Mijn aanvraag',
  description: 'Omschrijving',
  identificatie: 'ZAAK-2026-001',
  detailUrl: '/mijn-zaken/1',
  date: '28 december 2026',
  address: 'Dorpsstraat 1',
  renderAsHeading: true,
};

const LOOKUP = {
  true: ['true', true],
  false: ['false', false],
  invalid: [
    { title: undefined },
    { identificatie: undefined },
    { title: 0 },
    { description: null },
    { identificatie: 123 },
    { detailUrl: true },
    { date: 15 },
    { address: {} },
    { renderAsHeading: '' },
    { renderAsHeading: 'yes' },
  ],
} as const;

describe('test HomePluginCard zod schema', () => {
  it('accepts the card data Django renders', () => {
    expect(HomePluginCardPropsSchema.parse(CARD_DATA)).toEqual(CARD_DATA);
  });

  it('defaults renderAsHeading to false', () => {
    const { renderAsHeading: _, ...data } = CARD_DATA;
    expect(HomePluginCardPropsSchema.parse(data).renderAsHeading).toBe(false);
  });

  it('accepts a card with only the required props', () => {
    const { title, identificatie } = CARD_DATA;
    expect(
      HomePluginCardPropsSchema.safeParse({ title, identificatie }).success
    ).toBe(true);
  });

  it('parses renderAsHeading correctly', () => {
    LOOKUP.true.forEach((type) => {
      expect(
        HomePluginCardPropsSchema.parse({ ...CARD_DATA, renderAsHeading: type })
          .renderAsHeading
      ).toBe(true);
    });

    LOOKUP.false.forEach((type) => {
      expect(
        HomePluginCardPropsSchema.parse({ ...CARD_DATA, renderAsHeading: type })
          .renderAsHeading
      ).toBe(false);
    });
  });

  it('rejects invalid card data', () => {
    LOOKUP.invalid.forEach((change) => {
      expect(
        HomePluginCardPropsSchema.safeParse({ ...CARD_DATA, ...change })
          .success,
        JSON.stringify(change)
      ).toBe(false);
    });
  });
});
