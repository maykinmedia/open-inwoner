import { describe, expect, it } from 'vitest';
import { z } from './zod';
import { booleanAttribute, jsonScriptProps } from './schemas';

describe('booleanAttribute', () => {
  const schema = booleanAttribute();

  it.each([
    ['true', true],
    ['false', false],
    [true, true],
    [false, false],
  ])('parses %j to %j', (input, expected) => {
    expect(schema.parse(input)).toBe(expected);
  });

  it.each(['', 'yes', 'TRUE', '1', 1, null])('rejects %j', (input) => {
    expect(schema.safeParse(input).success).toBe(false);
  });
});

describe('jsonScriptProps', () => {
  const dataSchema = z.object({
    title: z.string(),
    count: z.number(),
    size: z.number().default(1),
  });
  const schema = jsonScriptProps(dataSchema, 'dataId');

  it('has the data fields and the id prop', () => {
    expect(Object.keys(schema.shape)).toEqual([
      'title',
      'count',
      'size',
      'dataId',
    ]);
  });

  it('accepts only the id of the script tag', () => {
    expect(schema.parse({ dataId: 'data-1' })).toEqual({
      dataId: 'data-1',
      size: 1,
    });
  });

  it('accepts the data as props', () => {
    expect(schema.parse({ title: 'Hi', count: 1 })).toEqual({
      title: 'Hi',
      count: 1,
      size: 1,
    });
  });

  it('rejects props without the id or data', () => {
    const result = schema.safeParse({});
    expect(result.success).toBe(false);
    expect(result.error?.issues[0].message).toBe('Set dataId or the data');
  });

  it('rejects only a field with a default, which is no data', () => {
    expect(schema.safeParse({ size: 2 }).success).toBe(false);
  });

  it('still validates the data fields that are set', () => {
    expect(schema.safeParse({ count: '1' }).success).toBe(false);
  });

  it('rejects an id that is not a string', () => {
    expect(schema.safeParse({ dataId: 1 }).success).toBe(false);
  });
});
