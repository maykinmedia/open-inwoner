import { describe, expect, it } from 'vitest';
import { ParagraphPropsSchema } from './schema';

const LOOKUP = {
  purpose: {
    valid: ['lead'],
    invalid: ['intro', '', 'LEAD', 0, true, null, {}],
  },
  className: {
    valid: ['nl-paragraph--oip-muted', 'one two', ''],
    invalid: [0, true, null, [], {}],
  },
} as const;

describe('test Paragraph zod schema', () => {
  it('accepts no props', () => {
    expect(ParagraphPropsSchema.parse({})).toEqual({});
  });

  it('accepts valid props', () => {
    LOOKUP.purpose.valid.forEach((purpose) => {
      expect(ParagraphPropsSchema.parse({ purpose })).toEqual({ purpose });
    });

    LOOKUP.className.valid.forEach((className) => {
      expect(ParagraphPropsSchema.parse({ className })).toEqual({ className });
    });
  });

  it('rejects invalid props', () => {
    LOOKUP.purpose.invalid.forEach((purpose) => {
      expect(ParagraphPropsSchema.safeParse({ purpose }).success).toBe(false);
    });

    LOOKUP.className.invalid.forEach((className) => {
      expect(ParagraphPropsSchema.safeParse({ className }).success).toBe(false);
    });
  });
});
