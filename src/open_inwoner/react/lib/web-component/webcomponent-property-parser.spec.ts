import { afterEach, describe, expect, it, vi } from 'vitest';
import { z } from 'zod';
import {
  isStrictValidation,
  parseWebComponentProps,
  WebComponentPropsError,
} from './webcomponent-property-parser';

const schema = z.object({
  title: z.string(),
  count: z.number().default(0),
});

describe('parseWebComponentProps', () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it('returns parsed props with defaults applied', () => {
    expect(parseWebComponentProps({ title: 'Hi' }, schema)).toEqual({
      title: 'Hi',
      count: 0,
    });
  });

  it('validates strictly under vitest', () => {
    expect(isStrictValidation()).toBe(true);
  });

  it('throws on invalid props when strict', () => {
    expect(() =>
      parseWebComponentProps({ title: 1 }, schema, 'oip-example', true)
    ).toThrow(WebComponentPropsError);
  });

  it('includes the component name and issues in the error', () => {
    try {
      parseWebComponentProps({}, schema, 'oip-example');
      expect.unreachable();
    } catch (error) {
      expect(error).toBeInstanceOf(WebComponentPropsError);
      const propsError = error as WebComponentPropsError;
      expect(propsError.componentName).toBe('oip-example');
      expect(propsError.message).toContain('oip-example');
      expect(propsError.issues[0].path).toEqual(['title']);
    }
  });

  it('returns the unvalidated props when not strict', () => {
    vi.spyOn(console, 'error').mockImplementation(() => {});

    const props = { title: 1 };
    const result = parseWebComponentProps(props, schema, 'oip-example', false);

    expect(result).toBe(props);
  });

  it('logs the error message as a string when not strict', () => {
    // A string reads the same in every browser, which the E2E tests rely on.
    const consoleError = vi
      .spyOn(console, 'error')
      .mockImplementation(() => {});

    const props = { title: 1 };
    parseWebComponentProps(props, schema, 'oip-example', false);

    expect(consoleError).toHaveBeenCalledExactlyOnceWith(
      expect.stringContaining('[web-component:oip-example] invalid props'),
      props
    );
  });

  it('does not throw without a component name when not strict', () => {
    vi.spyOn(console, 'error').mockImplementation(() => {});
    expect(() =>
      parseWebComponentProps({}, schema, undefined, false)
    ).not.toThrow();
  });
});
