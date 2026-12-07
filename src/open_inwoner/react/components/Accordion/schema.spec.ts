import { describe, expect, it } from 'vitest';
import { AccordionPropsSchema } from './schema';

const LOOKUP = {
  true: ['true', true],
  false: ['false', false],
  invalid: ['yes', '', 0, [], {}, Infinity, 'random string'],
} as const;

describe('test Accordion zod schema', () => {
  it('defaults initialOpen to false', () => {
    expect(AccordionPropsSchema.parse({})).toEqual({ initialOpen: false });
  });

  it('parses the schema correctly', () => {
    LOOKUP.true.forEach((type) => {
      expect(AccordionPropsSchema.parse({ initialOpen: type })).toEqual({
        initialOpen: true,
      });
    });

    LOOKUP.false.forEach((type) => {
      expect(AccordionPropsSchema.parse({ initialOpen: type })).toEqual({
        initialOpen: false,
      });
    });
  });

  it('rejects other types', () => {
    LOOKUP.invalid.forEach((type) => {
      expect(
        AccordionPropsSchema.safeParse({ initialOpen: type }).success
      ).toBe(false);
    });
  });
});
