import { describe, expect, it } from 'vitest';
import { HomePluginSectionPropsSchema } from './schema';

const SECTION_DATA = {
  title: 'Mijn plugin sectie',
  nextUrl: '/volgende-pagina',
  nextUrlLabel: 'Lees verder',
  showIndicator: true,
  columns: 2,
};

const LOOKUP = {
  // Django changed or dropped a key, or sent the wrong type
  invalid: [
    { columns: undefined },
    { columns: 'twee' },
    { columns: 0 },
    { title: 0 },
    { showIndicator: 'yes' },
  ],
} as const;

describe('test HomePluginSection zod schema', () => {
  it('accepts the section data Django renders', () => {
    expect(HomePluginSectionPropsSchema.parse(SECTION_DATA)).toEqual(
      SECTION_DATA
    );
  });

  it('defaults showIndicator to false', () => {
    expect(HomePluginSectionPropsSchema.parse({ columns: 2 })).toEqual({
      columns: 2,
      showIndicator: false,
    });
  });

  it('converts HTML attributes to the right type', () => {
    expect(
      HomePluginSectionPropsSchema.parse({
        columns: '2',
        showIndicator: 'true',
      })
    ).toEqual({ columns: 2, showIndicator: true });

    expect(
      HomePluginSectionPropsSchema.parse({
        columns: '2',
        showIndicator: 'false',
      })
    ).toEqual({ columns: 2, showIndicator: false });
  });

  it('rejects invalid section data', () => {
    LOOKUP.invalid.forEach((change) => {
      expect(
        HomePluginSectionPropsSchema.safeParse({ ...SECTION_DATA, ...change })
          .success,
        JSON.stringify(change)
      ).toBe(false);
    });
  });
});
